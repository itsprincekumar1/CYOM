from datetime import date
from typing import Literal
from uuid import UUID
import secrets

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from psycopg.types.json import Jsonb
from pydantic import BaseModel, Field, EmailStr, ConfigDict

from . import documents,mail
from .accounts import current,connection,guard,digest,throttle, Workspace

router=APIRouter(prefix="/student",dependencies=[Depends(guard)])

def verified(user=Depends(current)):
    if not user["verified"]:
        raise HTTPException(403,"Verify your email first.")
    return user

@router.post("/guardian")
def guardian(data:mail.Address,user=Depends(verified),db=Depends(connection)):
    address=data.email.lower()
    if address==user["email"]:
        raise HTTPException(422,"Use your guardian’s email.")
    throttle(db,"guardian:"+user["email"])
    code=secrets.token_urlsafe(24)
    db.execute("""INSERT INTO email_actions VALUES (%s,'guardian',%s,now()+interval '20 minutes')
    ON CONFLICT(student_id,purpose) DO UPDATE SET digest=excluded.digest,expires_at=excluded.expires_at""",(user["id"],digest(address+":"+code)))
    mail.deliver(address,"guardian",code)
    return {"sent":True}

class Profile(BaseModel):
    model_config=ConfigDict(str_strip_whitespace=True,str_max_length=120)
    name:str=Field(min_length=1)
    dob:date
    guardian:EmailStr|None=None
    code:str=""
    board:Literal["CBSE","ICSE/ISC","Bihar","UP","MP"]
    grade:int=Field(ge=6,le=12)
    language:Literal["English","Hindi","Urdu","Sanskrit","Punjabi"]
    subjects:list[str]=Field(min_length=1,max_length=30)
    goal:str=""
    target:date|None=None
    minutes:int=Field(ge=1,le=1440)
    school:str=""
    city:str=""

@router.get("/profile")
def profile(user=Depends(verified),db=Depends(connection)):
    row=db.execute("SELECT details FROM student_profiles WHERE student_id=%s",(user["id"],)).fetchone()
    return {"profile":row["details"] if row else None}

@router.post("/profile")
def onboard(data:Profile,user=Depends(verified),db=Depends(connection)):
    today=date.today()
    age=today.year-data.dob.year-((today.month,today.day)<(data.dob.month,data.dob.day))
    if age<1 or not all(data.subjects):
        raise HTTPException(422,"Check birth date and subjects.")
    if age<18:
        if not data.guardian or not data.code or mail.consume(db,data.guardian.lower()+":"+data.code,"guardian")!=user["id"]:
            raise HTTPException(403,"Guardian approval required.")
    saved=data.model_dump(mode="json",exclude={"code"})
    if not db.execute("""INSERT INTO student_profiles VALUES (%s,%s,CASE WHEN %s THEN now() END)
    ON CONFLICT DO NOTHING RETURNING student_id""",(user["id"],Jsonb(saved),age<18)).fetchone():
        raise HTTPException(409,"Profile already exists.")
    return saved

def ready(user=Depends(verified),db=Depends(connection)):
    info=profile(user,db)["profile"]
    if not info:
        raise HTTPException(403,"Complete your profile first.")
    return dict(user,profile=info)

class Collection(Workspace):
    subject:str=Field(min_length=1,max_length=120)

@router.post("/collections")
def create(data:Collection,user=Depends(ready),db=Depends(connection)):
    info=user["profile"]
    if data.subject not in info["subjects"]:
        raise HTTPException(422,"Choose a profile subject.")
    row=db.execute("""INSERT INTO projects(workspace_id,name,subject,grade,board)
    SELECT id,%s,%s,%s,%s FROM workspaces WHERE owner_id=%s ORDER BY created_at LIMIT 1
    ON CONFLICT DO NOTHING RETURNING id""",(data.name,data.subject,info["grade"],info["board"],user["id"])).fetchone()
    if not row:
        raise HTTPException(409,"Choose another collection name.")
    db.execute("INSERT INTO student_collections(project_id) VALUES (%s)",(row["id"],))
    return row

@router.get("/collections")
def listing(user=Depends(ready),db=Depends(connection)):
    return db.execute("""SELECT p.id,p.name,p.subject,c.question_count,
    ARRAY(SELECT status FROM documents WHERE project_id=p.id) AS files,
    ARRAY(SELECT json_build_object('id',id,'minutes',minutes,'marks',marks,'count',question_count)
    FROM papers WHERE project_id=p.id ORDER BY created_at DESC) AS papers
    FROM projects p JOIN student_collections c ON p.id=c.project_id JOIN workspaces w ON w.id=p.workspace_id
    WHERE w.owner_id=%s ORDER BY p.created_at DESC""",(user["id"],)).fetchall()

def owned(cid:UUID,user=Depends(ready),db=Depends(connection)):
    row=db.execute("""SELECT c.*,p.subject FROM student_collections c JOIN projects p ON p.id=c.project_id
    JOIN workspaces w ON w.id=p.workspace_id WHERE p.id=%s AND w.owner_id=%s FOR UPDATE OF p,c""",(cid,user["id"])).fetchone()
    if not row:
        raise HTTPException(404,"Collection unavailable.")
    return row

@router.post("/collections/{cid}/upload")
async def upload(request:Request,response:Response,c=Depends(owned),db=Depends(connection)):
    if not request.headers.get("x-filename","").lower().endswith((".pdf",".docx")):
        raise HTTPException(415,"Select PDF or DOCX.")
    pid=c["project_id"]
    if db.execute("SELECT count(*) n FROM documents WHERE project_id=%s",(pid,)).fetchone()["n"]>=20:
        raise HTTPException(413,"Generate a paper before adding more files.")
    data=await documents.upload_body(request,pid)
    return documents.upload(request,response,data,pid,db)
@router.post("/collections/{cid}/generate")
def generate(c=Depends(owned),db=Depends(connection)):
    from . import papers
    return papers.generate(db,c)

@router.post("/collections/{cid}/clear")
def clear(c=Depends(owned),db=Depends(connection)):
    db.execute("DELETE FROM documents WHERE project_id=%s AND status IN ('failed','quarantined','needs_ocr')",(c["project_id"],))
    return {"cleared":True}
