from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import Field

from .accounts import Workspace, connection, guard, owned
from .api_tools import pagination, replay


class ProjectName(Workspace):
    board: Literal["", "CBSE", "ICSE", "State board"] = ""
    state_board: str = Field(default="", max_length=120)
    grade: int | None = Field(default=None, ge=6, le=12)
    subject: str = Field(default="", max_length=120)


router = APIRouter(prefix="/workspaces/{workspace_id}/projects", dependencies=[Depends(guard)])


@router.get("")
def list_projects(space=Depends(owned), db=Depends(connection), page=Depends(pagination)):
    return page(
        db.execute(
            """SELECT id, name, created_at,board,state_board,grade,subject FROM projects
           WHERE workspace_id=%s ORDER BY created_at DESC, id""",
            (space["id"],),
        ).fetchall()
    )


@router.post("", status_code=201)
def create_project(request: Request, data: ProjectName, space=Depends(owned), db=Depends(connection)):
    token, row = replay(db, request, "projects", "workspace_id", space["id"], data.name)
    if row:
        saved = db.execute(
            "SELECT id,name,created_at,board,state_board,grade,subject FROM projects WHERE id=%s",
            (row["id"],),
        ).fetchone()
        if any(saved[k] != value for k, value in data.model_dump().items()):
            raise HTTPException(409, "Request key already used.")
        return saved
    project = db.execute(
        """INSERT INTO projects(workspace_id, name,creation_key,board,state_board,grade,subject) VALUES (%s, %s,%s,%s,%s,%s,%s)
           ON CONFLICT DO NOTHING RETURNING id, name, created_at,board,state_board,grade,subject""",
        (space["id"], data.name, token, data.board, data.state_board, data.grade, data.subject),
    ).fetchone()
    if not project:
        raise HTTPException(409, "This workspace already has a project with that name.")
    return project
