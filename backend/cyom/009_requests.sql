ALTER TABLE workspaces ADD COLUMN creation_key uuid, ADD UNIQUE(owner_id,creation_key);
ALTER TABLE projects ADD COLUMN creation_key uuid, ADD UNIQUE(workspace_id,creation_key);
