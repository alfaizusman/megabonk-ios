"""Generate two small original test mods, without game assets or external code."""
import hashlib, json, pathlib, struct, sys, zlib, zipfile

def chunk(kind,data):return struct.pack('!I',len(data))+kind+data+struct.pack('!I',zlib.crc32(kind+data)&0xffffffff)
def icon():
    # Original teal bolt on a dark square; pure test fixture.
    rows=[]
    for y in range(32):
        row=bytearray([0])
        for x in range(32):
            lit=(4<=x<=13 and 9<=y<=20 and x+y>=17) or (10<=x<=25 and 14<=y<=20) or (18<=x<=25 and 11<=y<=26 and x+y<=43)
            row.extend((57,223,190,255) if lit else (18,33,42,255))
        rows.append(bytes(row))
    return b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('!2I5B',32,32,8,6,0,0,0))+chunk(b'IDAT',zlib.compress(b''.join(rows)))+chunk(b'IEND',b'')
def write(out,name,manifest,payload):
    with zipfile.ZipFile(out/name,'w',zipfile.ZIP_DEFLATED) as z:
        z.writestr('manifest.json',json.dumps(manifest,indent=2))
        for n,b in payload.items():z.writestr(n,b)
def main(out):
    out.mkdir(parents=True,exist_ok=True)
    write(out,'Example-Speed-Lua.zip',{'id':'ios-example-speed','api':1,'enabled':False,'hook':'move_speed_multiplier'},{'main.lua':b'return 1.15\n'})
    payload={'main.lua':b'local n=0\nreturn {attack=function(level,target) n=n+1; if n%3==0 then return 1.25 end; return 1 end}\n','icon.png':icon()}
    manifest={'id':'ios-example-bolt','api':3,'kind':'content','files':[{'path':n,'size':len(b),'sha256':hashlib.sha256(b).hexdigest()} for n,b in payload.items()],
              'weapon':{'id':'bolt','name':'Practice Bolt','description':'Every third attack deals 25% more damage.','effect':'lightning','icon':'icon.png','damage':8,'cooldown':1.5,'range':10,'chainRange':3,'chainProc':0.25,'bounces':1}}
    write(out,'Example-Practice-Bolt.zip',manifest,payload)
if __name__=='__main__':main(pathlib.Path(sys.argv[1]))
