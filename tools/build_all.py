"""Run from Voxbotz/ with SDK 1.2, Pillow, NumPy and Zig. The normal build uses stock tools/build.py.
The panel plates in tools/chassis/ are baked art (tools/panel_paint.py, then Blender: tools/render_plates.py); this never runs Blender.
Order: parameter contract -> engine probe -> native build (parameter list) -> skin: live parts on the plates (skins/) ->
logo check -> tile -> native + arm32 + arm64 -> host_sim -> preset report -> previews -> zip."""
import os,sys,subprocess,shutil,json,wave,math,struct,zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
root=Path(__file__).resolve().parents[1]
os.chdir(root)
sdk=Path(os.environ.get('MPC_SDK',root.parents[1])).resolve()
hand=Path(os.environ.get('GC_HANDBOOK',sdk/'plugins/GreasyCratez-Handbook'))
py=sys.executable
def run(*args,log=None,env=None):
    print('>',*args,flush=True)
    r=subprocess.run(args,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,env=env)
    text=r.stdout.decode(errors='replace')
    print(text,flush=True)
    if log:Path('build/'+log).write_text(text,encoding='utf8')
    r.check_returncode()
    return text
def together(*jobs):
    """Independent commands at the same time: (args, log) pairs. Prints each in full, fails if any failed."""
    def one(job):
        args,log=job
        r=subprocess.run([str(a) for a in args],stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
        text=r.stdout.decode(errors='replace')
        if log:Path('build/'+log).write_text(text,encoding='utf8')
        return args,r.returncode,text
    with ThreadPoolExecutor(len(jobs)) as pool:done=list(pool.map(one,jobs))
    for args,code,text in done:print('>',*args);print(text,flush=True)
    bad=[' '.join(map(str,args)) for args,code,_ in done if code]
    if bad:sys.exit('FAILED: '+'; '.join(bad))
def wide(src,dst):
    """Release screenshot: the 1280x628 page centred on 1280x640, edge rows repeated."""
    from PIL import Image
    a=Image.open(src).convert('RGB');top=(640-a.height)//2
    b=Image.new('RGB',(a.width,640));b.paste(a,(0,top))
    b.paste(a.crop((0,0,a.width,1)).resize((a.width,top)),(0,0))
    b.paste(a.crop((0,a.height-1,a.width,a.height)).resize((a.width,640-top-a.height)),(0,top+a.height))
    b.save(dst)
def main():
    ext='.exe' if os.name=='nt' else ''
    lib='dll' if ext else 'dylib' if sys.platform=='darwin' else 'so'
    dll='build/native/voxbotz.'+lib
    mic=root/'Voxbotz Send'
    micdll=mic/'build/native'/('voxbotz-send.'+lib)
    sim=sdk/'.sdk-tools'/('host_sim'+ext)
    report=sdk/'.sdk-tools'/('preset_report_check'+ext)
    Path('build/demo').mkdir(exist_ok=True,parents=True)
    run(py,'tools/panel.py')
    run(py,'tools/bank.py',*(['--level'] if '--level' in sys.argv else []))    # --level: one levelling step from the last probe
    # Optional local driver for environments that supply compiler front end and linker separately.
    driver=os.environ.get('VOXBOTZ_CC_DRIVER')
    builder=os.environ.get('VOXBOTZ_BUILD_DRIVER',str(sdk/'tools/build.py'))
    if driver:compiler=[py,driver]
    else:
        sys.path.insert(0,str(sdk/'tools'))
        from build import find_zig
        compiler=find_zig()+['c++']
    probe=root/'build'/('probe'+ext)
    for home in (root,mic):shutil.rmtree(home/'skins',ignore_errors=True)
    together(([*compiler,'-std=c++17','-O2','-I'+str(sdk/'framework'),'-o',probe,'tests/probe.cpp'],None),
             ([py,builder,root,'--target','native'],'native.log'),
             ([py,builder,mic,'--target','native'],'mic-native.log'))
    together(([py,'tools/run_probe.py',*(['--wav'] if '--wav' in sys.argv else [])],'probe.log'),
             ([py,'tools/make_skin.py','build/params.json','skins','--preview','docs/skin-preview'],'skin.log'),
             ([py,'tools/make_skin.py',mic/'build/params.json',mic/'skins','--preview','docs/skin-preview','--send'],'mic-skin.log'))
    if (hand/'tools/logo_check.py').exists():run(py,hand/'tools/logo_check.py',root)
    run(py,sdk/'tools/make_tile.py',root,'--background','build/tile_art.png','--dim','0.12','--blur','0','--accent','#ffb040','--preview','build/grid.png')
    together(([py,builder,root],'sdk.log'),([py,builder,mic],'mic-sdk.log'))
    checks=[([sim,dll,'test','--wav','build/test.wav'],'host.log'),([sim,micdll,'test','--wav','build/mic-test.wav'],'mic-host.log'),
            ([py,sdk/'tools/preview_ui.py',root],'preview.log'),([py,sdk/'tools/preview_ui.py',mic],'mic-preview.log')]
    if report.exists():checks+=[([report,dll],'preset.log'),([report,micdll],'mic-preset.log')]
    else:print('Preset reporting checker unavailable. Run before release.')
    e2e=root/'build'/('plugin_e2e'+ext)
    run(*compiler,'-std=c++17','-O2','-I'+str(sdk/'framework'),'-Isrc','-o',str(e2e),'tests/plugin_e2e.cpp',*([] if ext else ['-ldl']))
    checks.append(([e2e,root/dll,micdll],'e2e.log'))
    together(*checks)
    dest=root/'docs/skin-preview/sdk';dest.mkdir(exist_ok=True,parents=True)   # the SDK's own render of the skin files
    for path in Path('build/preview').glob('TUI*.png'):shutil.copy(path,dest)
    shots=root/'docs/screenshots';shots.mkdir(exist_ok=True,parents=True)
    wide('docs/skin-preview/1-VOX.png',shots/'voxbotz.png')
    wide('docs/skin-preview/SEND.png',shots/'voxbotz-send.png')
    together(([py,sdk/'tools/package.py',root],None),([py,sdk/'tools/package.py',mic],None))
    for home,slug in ((root,'voxbotz'),(mic,'voxbotz-send')):
        with zipfile.ZipFile(home/'dist'/(slug+'-'+json.loads((home/'plugin.json').read_text(encoding='utf8'))['version']+'-mpc.zip')) as z:
            assert z.testzip() is None
            for arch in ('arm32','arm64'):
                assert any(n.endswith('VST/'+slug+'-'+arch+'.so') for n in z.namelist())
    print("Voxbotz and Voxbotz Send: standalone builds and tests complete")
if __name__=='__main__':main()
