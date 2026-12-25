from fastapi import APIRouter, Depends, HTTPException

from .accounts import Workspace as ProjectName
from .accounts import connection, guard, owned

router = APIRouter(prefix="/workspaces/{workspace_id}/projects", dependencies=[Depends(guard)])


@router.get("")
def list_projects(space=Depends(owned), db=Depends(connection)):
    return db.execute(
        """SELECT id, name, created_at FROM projects
           WHERE workspace_id=%s ORDER BY created_at DESC, id""",
        (space["id"],),
    ).fetchall()


@router.post("", status_code=201)
def create_project(data: ProjectName, space=Depends(owned), db=Depends(connection)):
    project = db.execute(
        """INSERT INTO projects(workspace_id, name) VALUES (%s, %s)
           ON CONFLICT DO NOTHING RETURNING id, name, created_at""",
        (space["id"], data.name),
    ).fetchone()
    if not project:
        raise HTTPException(409, "This workspace already has a project with that name.")
    return project
