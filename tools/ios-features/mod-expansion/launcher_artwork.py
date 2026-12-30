"""Stage a builder-supplied artwork ZIP without adding its files to Git history."""
from pathlib import Path
import io, os, struct, urllib.parse, urllib.request, zipfile
NAMES = ("home.jpg", "skins.jpg", "gameplay.jpg", "settings.jpg")
MAX_IMAGE = 2 * 1024 * 1024
MAX_ZIP = 9 * 1024 * 1024
# Official publisher-provided Steam storefront capsule. Optional default for
# the title screen, never used to replace supplied custom backgrounds.
OFFICIAL_HOME = "https://shared.fastly.steamstatic.com/store_item_assets/steam/apps/3405340/8c557b0ace38af77f6e49eaa6aafa29ccea4b987/capsule_616x353_2x.jpg"

def jpeg_size(data):
    if not (4 <= len(data) <= MAX_IMAGE and data.startswith(b"\xff\xd8") and data.endswith(b"\xff\xd9")):
        raise ValueError("Not a bounded JPEG")
    i=2
    while i+4 <= len(data):
        if data[i] != 255: raise ValueError("Bad JPEG marker")
        while i < len(data) and data[i]==255: i+=1
        if i >= len(data): break
        marker=data[i]; i+=1
        if marker==0xda or marker==0xd9: break
        if marker in (0x01,*range(0xd0,0xd8)): continue
        if i+2>len(data): raise ValueError("Truncated JPEG")
        length=struct.unpack_from(">H",data,i)[0]
        if length<2 or i+length>len(data): raise ValueError("Invalid JPEG segment")
        if marker in (0xc0,0xc1,0xc2,0xc3,0xc5,0xc6,0xc7,0xc9,0xca,0xcb,0xcd,0xce,0xcf):
            if length<8: raise ValueError("Invalid dimensions")
            h,w=struct.unpack_from(">HH",data,i+3)
            if not (1<=w<=2560 and 1<=h<=1600 and w*h<=4096000): raise ValueError("Artwork dimensions")
            return w,h
        i+=length
    raise ValueError("Missing JPEG dimensions")

def parse_zip(raw):
    if len(raw)>MAX_ZIP: raise ValueError("Artwork archive too large")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        infos=z.infolist()
        if len(infos)!=len(NAMES) or set(i.filename for i in infos)!=set(NAMES):
            raise ValueError("Expected exactly four named JPEGs")
        files={}
        for info in infos:
            if info.is_dir() or info.file_size>MAX_IMAGE or info.flag_bits&1:
                raise ValueError("Invalid artwork entry")
            data=z.read(info); jpeg_size(data); files[info.filename]=data
        return files

def download(url, max_size, timeout):
    p=urllib.parse.urlsplit(url)
    if p.scheme!="https" or not p.hostname or p.username or p.password: raise ValueError("Expected HTTPS artwork link")
    req=urllib.request.Request(url,headers={"User-Agent":"Megabonk-iOS-launcher-build/1","Accept":"application/zip,image/jpeg,*/*"})
    with urllib.request.urlopen(req,timeout=timeout) as r:
        if urllib.parse.urlsplit(r.geturl()).scheme!="https": raise ValueError("Non HTTPS redirect")
        data=r.read(max_size+1)
        if len(data)>max_size: raise ValueError("Artwork response too large")
        return data

def install_artwork(assets, local=None, enabled=False):
    destination=assets/"StreamingAssets"/"MegabonkLauncher"
    files={}
    if local and all((local/n).is_file() for n in NAMES):
        files={n:(local/n).read_bytes() for n in NAMES}
        for data in files.values(): jpeg_size(data)
    elif enabled:
        url=os.environ.get("LAUNCHER_ART_ZIP_URL","").strip()
        if url:
            try: files=parse_zip(download(url,MAX_ZIP,30))
            except Exception as e: print("IOS_LAUNCHER_ARTWORK_FALLBACK:",type(e).__name__)
        if not files:
            try:
                raw=download(OFFICIAL_HOME,MAX_IMAGE,10); jpeg_size(raw); files={"home.jpg":raw}
                print("IOS_LAUNCHER_OFFICIAL_HOME_ONLY")
            except Exception as e: print("IOS_LAUNCHER_DEFAULT_GRADIENT:",type(e).__name__)
    if files:
        destination.mkdir(parents=True,exist_ok=True)
        for name,data in files.items(): (destination/name).write_bytes(data)
    print("IOS_LAUNCHER_ARTWORK_READY",len(files))
    return files
