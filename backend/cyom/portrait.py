"""Optional, owner-only profile thumbnails."""

from io import BytesIO

from fastapi import APIRouter, Depends, HTTPException, Request
from PIL import Image, ImageOps

from .accounts import connection, guard
from .storage import cipher
from .student import ready

router = APIRouter(prefix="/student", dependencies=[Depends(guard)])


def thumbnail(data):
    try:
        with Image.open(BytesIO(data), formats=["JPEG", "PNG"]) as source:
            if source.width * source.height > 12_000_000:
                raise ValueError()
            square = ImageOps.fit(ImageOps.exif_transpose(source).convert("RGB"), (160, 160))
            square.info.clear()
            out = BytesIO()
            square.save(out, format="JPEG", quality=86)
            return out.getvalue()
    except (OSError, ValueError, Image.DecompressionBombError):
        raise HTTPException(422, "Select a readable JPEG or PNG up to 12 megapixels.") from None


@router.post("/portrait")
async def upload(request: Request, user=Depends(ready), db=Depends(connection)):
    data = bytearray()
    async for chunk in request.stream():
        if len(data) + len(chunk) > 3 * 1024**2:
            raise HTTPException(413, "Choose a photo up to 3 MiB.")
        data.extend(chunk)
    uid = user["id"]
    value = cipher().encrypt(uid.bytes + thumbnail(bytes(data)))
    db.execute("UPDATE student_profiles SET portrait=%s WHERE student_id=%s", (value, uid))
    return {"saved": True}


@router.post("/portrait/remove")
def remove(user=Depends(ready), db=Depends(connection)):
    db.execute("UPDATE student_profiles SET portrait=NULL WHERE student_id=%s", (user["id"],))
    return {"removed": True}


@router.get("/portrait")
def photo(user=Depends(ready), db=Depends(connection)):
    from base64 import b64encode

    uid = user["id"]
    data = db.execute("SELECT portrait FROM student_profiles WHERE student_id=%s", (uid,)).fetchone()[
        "portrait"
    ]
    if not data:
        return {"photo": None}
    raw = cipher().decrypt(bytes(data))
    if not raw.startswith(uid.bytes):
        raise HTTPException(503, "Photo unavailable.")
    return {"photo": "data:image/jpeg;base64," + b64encode(raw[16:]).decode()}
