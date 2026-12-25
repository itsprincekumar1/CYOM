from fastapi import APIRouter, Depends, HTTPException, Request

from .accounts import Workspace as ProjectName
from .accounts import connection, guard, owned
from .api_tools import pagination, replay

router = APIRouter(prefix="/workspaces/{workspace_id}/projects", dependencies=[Depends(guard)])


@router.get("")
def list_projects(space=Depends(owned), db=Depends(connection), page=Depends(pagination)):
    return page(
        db.execute(
            """SELECT id, name, created_at FROM projects
           WHERE workspace_id=%s ORDER BY created_at DESC, id""",
            (space["id"],),
        ).fetchall()
    )


@router.post("", status_code=201)
def create_project(request: Request, data: ProjectName, space=Depends(owned), db=Depends(connection)):
    token, row = replay(db, request, "projects", "workspace_id", space["id"], data.name)
    if row:
        return db.execute("SELECT id,name,created_at FROM projects WHERE id=%s", (row["id"],)).fetchone()
    project = db.execute(
        """INSERT INTO projects(workspace_id, name,creation_key) VALUES (%s, %s,%s)
           ON CONFLICT DO NOTHING RETURNING id, name, created_at""",
        (space["id"], data.name, token),
    ).fetchone()
    if not project:
        raise HTTPException(409, "This workspace already has a project with that name.")
    return project
