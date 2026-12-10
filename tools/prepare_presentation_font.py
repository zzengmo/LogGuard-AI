"""Download the verified official font release; extract only TTFs and license."""
import hashlib
import json
from pathlib import Path
import urllib.request
import zipfile

ROOT=Path(__file__).resolve().parents[1]
DEST=ROOT/'work/ppt_talk/fonts'
URL='https://github.com/orioncactus/pretendard/releases/download/v1.3.9/Pretendard-1.3.9.zip'
EXPECTED_BYTES=47304526


def main():
    DEST.mkdir(parents=True,exist_ok=True)
    archive=DEST/'Pretendard-1.3.9.zip'
    if not archive.exists():
        request=urllib.request.Request(URL,headers={'User-Agent':'LogGuard-Presentation/1.0'})
        with urllib.request.urlopen(request,timeout=60) as response,archive.with_suffix('.partial').open('wb') as target:
            while block:=response.read(1024*1024):target.write(block)
        archive.with_suffix('.partial').replace(archive)
    assert archive.stat().st_size==EXPECTED_BYTES
    wanted={'Pretendard-Regular.ttf','Pretendard-Bold.ttf'}
    files=[]
    with zipfile.ZipFile(archive) as z:
        for name in z.namelist():
            base=Path(name).name
            if base in wanted or base.lower() in {'ofl.txt','license.txt'}:
                target=DEST/base
                target.write_bytes(z.read(name))
                files.append({'name':base,'source_member':name,'sha256':hashlib.sha256(target.read_bytes()).hexdigest()})
    for name in wanted:assert (DEST/name).exists(),name
    from fontTools.ttLib import TTFont
    for name in wanted:
        font=TTFont(DEST/name)
        assert font['OS/2'].fsType==0,'Font embedding permission must be unrestricted.'
        family=font['name'].getDebugName(1)
        assert family and family.startswith('Pretendard')
        print(name,family,'fsType',font['OS/2'].fsType,'glyphs',len(font.getBestCmap()))
    (DEST/'font_source.json').write_text(json.dumps({'source':URL,'release':'v1.3.9','license':'SIL OFL 1.1','files':files},indent=2),encoding='utf-8')


if __name__=='__main__':main()
