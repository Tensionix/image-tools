from pathlib import Path
import json

import numpy as np
from PIL import Image
import pytest

from system_core.mapinfo import pens, fgis, workspace, stitch
from system_core.core.manifest import load_manifest
from system_core.core import operation_model as model


@pytest.fixture
def library(tmp_path,monkeypatch):
    folder = tmp_path/"Pens"
    folder.mkdir()
    active=tmp_path/"MAPINFOW.PEN"
    active.write_bytes(b"current")
    monkeypatch.setenv("APPDATA",str(tmp_path))
    monkeypatch.setattr(pens,"profile",lambda:active)
    for name in (pens.DEFAULT, "MAPINFOW_(MinEco_504).PEN","MAPINFOW_(MinEco).pen"):
        (folder/name).write_bytes(name.encode())
    monkeypatch.setattr(pens,"libraries",lambda:{p.name:p for p in folder.iterdir()})
    return folder


def test_manifest_and_defaults(library,tmp_path):
    node=model.find_node(load_manifest(Path(__file__).resolve().parents[1]/"config/tool_manifest.yaml"),"mapinfo_export")
    vals=model.form_values(node,{})
    assert vals["pen"]==pens.DEFAULT
    assert vals["source_mode"]=="folders" and vals["action"]=="export"
    assert vals["export_mode"]=="native" and vals["native_dpi_mode"]=="adaptive"
    assert vals["bundle"]=="files" and vals["to"]==["pdf_screen","png"]
    assert vals["export_flags"]==["rop","truecolor"]
    assert vals["fgis_check"] is False
    for flags in ([],["internal"],["truecolor","rop","internal"]):
        vals=model.form_values(node,{"export_flags":flags})
        assert model.build_parameters(node,vals,tmp_path/"in",tmp_path/"out")["export_flags"]==flags
    png=model.form_values(node,{"kind_input":"png","pen":pens.DEFAULT})
    assert not {"pen","export_flags"} & model.build_parameters(node,png,tmp_path/"in",tmp_path/"out").keys()


@pytest.mark.parametrize("enc",["cp1251","utf-8-sig","utf-16"])
def test_ini_project_and_subfolders(library,tmp_path,enc):
    a=tmp_path/"A"
    b=a/"ПЗЗ"
    b.mkdir(parents=True)
    ini=a/"ProjectOptions.ini"
    ini.write_text('PathXmlClassifier="Z:\\504\\Классификатор Минэконом приказ 65 (ПК).mixml"\r\n',encoding=enc)
    assert pens.resolve(b,"auto")["name"]==pens.DEFAULT
    assert not pens.resolve(b,"auto")["fallback"]
    local=b/"ProjectOptions.ini"
    local.write_text("PathXmlClassifier=Классификатор Минэконом приказ 504.mixml",encoding=enc)
    assert pens.resolve(b,"auto")["label"]=="MinEco 504"
    assert pens.resolve(b)["label"]=="MinEco 65"
    assert pens.preview({"folders":str(b)})["styles"]==["MinEco 65"]
    result=pens.preview({"pen":"auto","source_mode":"files","files":f'"{a}/1.wor"\n"{b}/2.wor"'})
    assert set(result["styles"])=={"MinEco 504","MinEco 65"}
    assert not result["missing"] and not result["fallback"]
    local.write_text("PathXmlClassifier=Классификатор Минэконом.mixml",encoding=enc)
    assert pens.resolve(b,"auto")["label"]=="MinEco"
    local.write_text("PathXmlClassifier=Минэконом приказ 503.mixml",encoding=enc)
    assert not pens.resolve(b,"auto")["sha256"]
    assert pens.resolve(b,"auto")["label"]=="MinEco 503"


def test_missing_classifier_and_bad_choice(library,tmp_path):
    assert pens.resolve(tmp_path,"auto")["fallback"]
    assert pens.resolve(tmp_path,"auto")["name"]==pens.DEFAULT
    (tmp_path/"ProjectOptions.ini").write_text("PathXmlClassifier=Unknown 65.mixml")
    assert pens.resolve(tmp_path,"auto")["fallback"]
    with pytest.raises(ValueError):
        pens.selected("../MAPINFOW.PEN")


def test_profile_rollback(library,monkeypatch):
    monkeypatch.setattr(pens,"_check_idle",lambda:None)
    active=pens.profile()
    before=active.stat()
    with pytest.raises(RuntimeError,match="cancel"):
        with pens._activate(active,pens.DEFAULT,pens.digest(library/pens.DEFAULT)):
            assert active.read_bytes()==pens.DEFAULT.encode()
            raise RuntimeError("cancel")
    assert active.read_bytes()==b"current" and active.stat().st_ino==before.st_ino
    assert not list(active.parent.glob("*.audion-backup"))
    with pens._activate(active,"active",pens.digest(active)):
        assert active.stat().st_ino==before.st_ino
    with pytest.raises(ValueError):
        with pens._activate(active,pens.DEFAULT,"bad"):
            pytest.fail()
    assert active.read_bytes()==b"current"


def test_unexpected_changes_retained(library,monkeypatch):
    monkeypatch.setattr(pens,"_check_idle",lambda:None)
    with pytest.raises(RuntimeError,match="PEN"):
        with pens._activate(pens.profile(),pens.DEFAULT,pens.digest(library/pens.DEFAULT)) as active:
            active.write_bytes(b"outside")
    assert active.read_bytes()==b"outside"
    assert active.with_name("MAPINFOW.PEN.audion-backup").read_bytes()==b"current"


def test_fgis(tmp_path):
    assert fgis.evaluate(200_000_000,[(299.9994,300)])["ok"]
    assert not fgis.evaluate(200_000_001,[(300,300)])["ok"]
    assert not fgis.evaluate(12,[(300,300),(300,150)])["ok"]
    assert not fgis.evaluate(12,[None])["ok"]
    path=tmp_path/"file.png"
    Image.new("RGB",(75,125)).save(path,dpi=(300,300))
    assert fgis.check_output(path,dict(format="png"))["ok"]


def test_edge_steps_and_hard_seams(tmp_path):
    g=workspace.Grid((1,1),(60,110),(0,40),(0,),300)
    tiles={(i,0):np.full((110,60,3),255,dtype="u1") for i in range(2)}
    for i in range(2):
        tiles[i,0][107+i]=0
        tiles[i,0][22+i:80, :, 2]=182
    check=lambda:None
    paths=stitch.boundaries(tiles,g,100,110,check,lambda s:None)
    arr=stitch.join(tiles,g,100,110,paths,tmp_path,check)
    assert np.all((arr[100:,:,0]==0).sum(axis=0)==1)
    tiles[0,0][23]=0
    with pytest.raises(stitch.SeamError):
        stitch.boundaries(tiles,g,100,110,check,lambda s:None)



@pytest.mark.parametrize("action",["plan","proof",None])
def test_wor_actions_without_confirmation(tmp_path,library,monkeypatch,action):
    from types import SimpleNamespace
    from system_core.mapinfo import service
    source=tmp_path/"workspaces"
    source.mkdir()
    (source/"one.wor").write_text('!Workspace\n!Version 700\n!Charset WindowsCyrillic\nLayout\nSet CoordSys Layout Units "in"\nCreate Frame (0,0) (1,1)\n')
    node=model.find_node(load_manifest(Path(__file__).resolve().parents[1]/"config/tool_manifest.yaml"),"mapinfo_export")
    target=tmp_path/"result"
    vals=model.form_values(node,dict(folders=str(source),mapinfo_processes=1,trim=False))
    if action:
        vals["action"]=action
    params=model.build_parameters(node,vals,source,target)
    assert "trusted" not in params
    rendered=[]
    def render(batch,w,h):
        rendered.append(batch.grid.dpi)
        return np.full((h,w,3),125,dtype="u1")
    monkeypatch.setattr(service,"assemble",render)
    monkeypatch.setattr(service,"ps32",lambda:Path(__file__))
    ctx=SimpleNamespace(operation=SimpleNamespace(parameters=params),paths=SimpleNamespace(workspace=tmp_path/"scratch"),
                        report_dir=tmp_path,cancelled=lambda:False,progress=lambda n:None,log=lambda msg:None)
    result=service.run(ctx)
    assert result["status"]=={"plan":"planned","proof":"preview",None:"done"}[action]
    assert rendered==([] if action=="plan" else [300])
    if action is None:
        assert {p.name for p in target.rglob("*") if p.is_file()}=={"one.png","one.pdf"}
    else:
        assert not list(target.rglob("*"))


@pytest.mark.parametrize("formats",[
    ["jpg"],["pdf_screen"],["pdf_screen","jpg","png"],["pdf_print","png","pdf_screen"]])
def test_wor_png_first_for_entire_queue(tmp_path,library,monkeypatch,formats):
    from types import SimpleNamespace
    import pikepdf
    from system_core.mapinfo import service,delivery
    source=tmp_path/"workspaces"
    source.mkdir()
    target=tmp_path/"result"
    for idx in (1,2):
        (source/f"{idx}.wor").write_text('!Workspace\n!Version 700\n!Charset WindowsCyrillic\nLayout\nSet CoordSys Layout Units "in"\nCreate Frame (0,0) (1,1)\n')
    node=model.find_node(load_manifest(Path(__file__).resolve().parents[1]/"config/tool_manifest.yaml"),"mapinfo_export")
    vals=model.form_values(node,dict(folders=str(source),export_mode="extended",bundle="folders",to=formats,fgis_check=True,mapinfo_processes=1))
    params=model.build_parameters(node,vals,source,target)
    events=[]
    ctx=SimpleNamespace(operation=SimpleNamespace(parameters=params),paths=SimpleNamespace(workspace=tmp_path/"scratch"),
                        report_dir=tmp_path,cancelled=lambda:False,progress=lambda n:None,log=lambda msg:None)
    def export(job,sheet,work):
        events.append("WOR")
        arr=np.full((302,302,3),255,dtype="u1")
        arr[1:-1,1:-1]=[22,33,int(sheet.stem)]
        return arr
    old_png=delivery.png
    def write_png(*args,**kwargs):
        old_png(*args,**kwargs)
        events.append("PNG")
    old_render=delivery.Delivery.render
    def deliver(engine,out,pages,path):
        assert events[:4]==["WOR","PNG","WOR","PNG"]
        assert all(file.is_file() for file,_,_ in pages.files)
        events.append(out.fmt)
        if source.exists():
            source.rename(tmp_path/"moved")
        old_render(engine,out,pages,path)
    monkeypatch.setattr(service.Job,"export",export)
    monkeypatch.setattr(service,"ps32",lambda:Path(__file__))
    monkeypatch.setattr(delivery,"png",write_png)
    monkeypatch.setattr(delivery.Delivery,"render",deliver)
    data=service.run(ctx)
    assert data["sources_released"] and events.count("PNG")==2
    assert {out["format"] for out in data["outputs"]}==set(formats)
    assert all(out["fgis"]["ok"] for out in data["outputs"])
    if "jpg" in formats and "pdf_screen" in formats:
        pdf=next(target.rglob("*.pdf"))
        with pikepdf.Pdf.open(pdf) as doc:
            assert len(doc.pages)==2
            for i,page in enumerate(doc.pages,1):
                assert page.Resources.XObject["/I0"].read_raw_bytes()==next(target.rglob(f"{i}.jpg")).read_bytes()



@pytest.mark.parametrize("width,expected",[(20,300),(80,200),(100,150),(140,125),(161,100),(210,94),(420,None)])
def test_native_step(width,expected):
    doc=workspace.Workspace("","",[f"Create Rect (0,0) ({width},3)"],[],"ascii","")
    choices=list(workspace.native_steps(doc,1))
    assert (choices[0][2].dpi if choices else None)==expected
    for w,h,g in choices:
        assert g.count==1 and w<=g.size[0]<=20000 and h<=g.size[1]<=20000


def test_adaptive_mixed_layouts_capped_per_report(tmp_path,library):
    job=native_job(tmp_path,[1],action="plan",all_layouts=True,native_dpi="600",bundle="files")
    layouts=[(594,420),(841,594),(4000,900),(5000,900),(900,5000)]
    wor=tmp_path/"in"/"1.wor"
    wor.write_text('!Workspace\n!Version 700\n!Charset WindowsCyrillic\n'+''.join(
        f'Layout\nSet CoordSys Layout Units "in"\nCreate Rect (0,0) ({w/25.4},{h/25.4})\n'
        for w,h in layouts))
    sheets=job.run()["sheets"]
    assert [s["render_dpi"] for s in sheets]==[300,300,100,98,98]
    assert all(max(s["device_pixels"])<=20000 and s["grid"]==[1,1] for s in sheets)
    doc=workspace.inspect_wor(wor)
    for n in (4,5):
        assert max(doc.extent(n,100))<20000
        assert max(workspace.geometry(*doc.extent(n,99),99,"native").size)>20000


def test_adaptive_low_dpi_recovery():
    doc=workspace.Workspace("","",["Create Rect (0,0) (210,210)"],[],"ascii","")
    first,retry=[g for _,_,g in workspace.native_steps(doc,1)]
    assert 50<=retry.dpi<first.dpi<100
    assert not workspace.fits_recovery(first) and workspace.fits_recovery(retry)


def test_recovery_only_after_failed_render():
    from system_core.mapinfo.bridge import render_failed
    doc=workspace.Workspace("","",["Create Rect (0,0) (117,140)"],[],"ascii","")
    (_,_,first),(_,_,second)=workspace.native_steps(doc,1)
    assert first.dpi==125 and not workspace.fits_recovery(first)
    assert second.dpi==100 and workspace.fits_recovery(second)
    assert workspace.fits_recovery(workspace.Grid((1,1),(16000,15000),(0,),(0,),125))
    assert not workspace.fits_recovery(workspace.Grid((1,1),(20001,100),(0,),(0,),125))
    head="12:00 Save Window 143 As file\n"
    for message in ["", " ERROR RENDERER_EXITED", " ERROR 0x8007000E", " ERROR Out of memory",
                    " ERROR Недостаточно памяти", " ERROR 0x800706BE"]:
        assert render_failed(head+message)
    for message in [" ERROR permission denied", " ERROR Cancelled", " saved t1 24\n ERROR permission denied"]:
        assert not render_failed(head+message)
    assert not render_failed("ERROR missing TAB")


def native_job(tmp_path, widths, **options):
    from types import SimpleNamespace
    from system_core.mapinfo.service import Job
    src=tmp_path/"in"
    src.mkdir()
    for n,w in enumerate(widths,1):
        (src/f"{n}.wor").write_text('!Workspace\n!Version 700\n!Charset WindowsCyrillic\nLayout\n'
                                  f'Set CoordSys Layout Units "in"\nCreate Rect (0,0) ({w},1)\n')
    node=model.find_node(load_manifest(Path(__file__).resolve().parents[1]/"config/tool_manifest.yaml"),"mapinfo_export")
    values=dict(folders=str(src),action="export",export_mode="native",trim=False,fgis_check=True,
                mapinfo_processes=4,to=["png","pdf_screen"],bundle="all")
    values.update(options)
    params=model.build_parameters(node,model.form_values(node,values),src,tmp_path/"out")
    assert "export_dpi" not in params and "method" not in params
    return Job(SimpleNamespace(operation=SimpleNamespace(parameters=params),paths=SimpleNamespace(workspace=tmp_path/"scratch"),
        report_dir=tmp_path,cancelled=lambda:False,progress=lambda n:None,log=lambda msg:None))


def test_native_parallel_fallback_and_delivery(tmp_path,library,monkeypatch):
    import threading
    import pikepdf
    from system_core.mapinfo import service
    job=native_job(tmp_path,[1,2,3,4],native_label_300=True)
    monkeypatch.setattr(service,"ps32",lambda:Path(__file__))
    barrier=threading.Barrier(4,timeout=10)
    def fake(batch,w,h):
        n=int(batch.doc.layouts[0].split(") (")[1].split(",")[0])
        if batch.grid.dpi==300:
            barrier.wait()
            if n==1:
                raise service.RenderFailure("0x8007000e")
        return np.full((h,w,3),n*50,dtype="u1")
    monkeypatch.setattr(service,"assemble",fake)
    data=job.run()
    assert [s["attempted_dpi"] for s in data["sheets"]]==[[300,200],[300],[300],[300]]
    assert data["sheets"][0]["pixels"]==[202,202]
    assert all(out["fgis"]["ok"] for out in data["outputs"])
    with Image.open(next(job.target.rglob("1.png"))) as im:
        assert im.size==(202,202) and im.info["dpi"]==pytest.approx((300,300),abs=.01)
    with pikepdf.open(next(job.target.rglob("*.pdf"))) as pdf:
        assert [int(page.Resources.XObject["/I0"].Width) for page in pdf.pages]==[202,602,902,1202]


def test_native_does_not_degrade_data_errors(tmp_path,library,monkeypatch):
    from system_core.mapinfo import service
    job=native_job(tmp_path,[1])
    job.plan()
    calls=[]
    def fail(batch,*size):
        calls.append(batch.grid.dpi)
        raise RuntimeError("missing table")
    monkeypatch.setattr(service,"assemble",fail)
    with pytest.raises(RuntimeError,match="missing table"):
        job.export(job.sheets[0],tmp_path)
    assert calls==[300]


def test_native_skip_unsafe_retry(tmp_path,library,monkeypatch):
    from system_core.mapinfo import service
    job=native_job(tmp_path,[1])
    job.plan()
    s=job.sheets[0]
    job.renders[s]=[(3,3,workspace.Grid((1,1),size,(0,),(0,),dpi))
                    for dpi,size in [(150,(19400,19000)),(125,(16000,15500)),(100,(12500,12300))]]
    calls=[]
    def fail(batch,*size):
        calls.append(batch.grid.dpi)
        raise MemoryError()
    monkeypatch.setattr(service,"assemble",fail)
    with pytest.raises(RuntimeError,match="расширенный"):
        job.export(s,tmp_path)
    assert calls==[150,100]


def test_native_without_retag(tmp_path,library):
    job=native_job(tmp_path,[140],action="plan")
    data=job.run()
    assert data["sheets"][0]["render_dpi"]==125
    assert all(o["pages"][0]["dpi"]==(125,125) for o in data["outputs"])



def test_native_limit_separate_from_tile_limit(monkeypatch):
    doc=workspace.Workspace("","",["Create Rect (0,0) (132,123)"],[],"ascii","")
    w,h,g=next(workspace.native_steps(doc,1))
    assert g.dpi==150 and g.size==(19948,18584) and g.count==1
    assert w*h>workspace.RECOVERY_PIXELS
    grid=workspace.geometry(w,h,150,"tiles")
    assert grid.count>1 and max(grid.size)<=19500
    assert workspace.geometry(w,h,150,"auto").count==1
    for dpi in (50,100,125,150,200,300,400,600,1200):
        grid=workspace.geometry(41200,33500,dpi,"auto")
        assert grid.count>1 and max(grid.size)<=19500
    monkeypatch.setattr(workspace,"extent",lambda *args:(20000,20000))
    assert next(workspace.native_steps(doc,1))[2].size==(20000,20000)
    monkeypatch.setattr(workspace,"extent",lambda *args:(20001,20000))
    assert list(workspace.native_steps(doc,1))==[]


def test_interpolation_hints_are_lists():
    manifest=load_manifest(Path(__file__).resolve().parents[1]/"config/tool_manifest.yaml")
    node=model.find_node(manifest,"downscale_percent")
    field=next(f for f in node.fields if f["id"]=="algorithm")
    for lang in ("hint","hint_ru"):
        assert [s.split()[1] for s in field[lang].splitlines()]==["Lanczos","Bicubic","Box","Nearest"]



def test_mapinfo_help_reaches_window_and_tree(library):
    import runpy
    root=Path(__file__).resolve().parents[1]
    node=model.find_node(load_manifest(root/"config/tool_manifest.yaml"),"mapinfo_export")
    action_field=runpy.run_path(str(root/"Skill/render_action_tree.py"))["action_field"]
    for field in node.fields:
        window=model.window_field(field)
        assert window["hint_ru"] and window["hint"],field["id"]
        tree=action_field(window)
        assert tree["help"]==window["hint_ru"]
        for option,widget in zip(window.get("options",[]),tree.get("options",[]),strict=True):
            assert option["tooltip"] and option["tooltip_ru"],(field["id"],option["value"])
            assert widget["help"]==option["tooltip_ru"]



def test_fixed_native_same_dpi_across_layouts(tmp_path,library):
    job=native_job(tmp_path,[1,80,100],native_dpi_mode="fixed",action="plan",native_label_300=True)
    data=job.run()
    assert data["fixed_dpi"]==150 and data["status"]=="planned"
    assert all(s["render_dpi"]==150 and s["grid"]==[1,1] and not s["recovery_dpi"] for s in data["sheets"])
    for out in data["outputs"]:
        for idx,page in zip(out["sheets"],out["pages"],strict=True):
            assert page["pixels"]==data["sheets"][idx-1]["pixels"]
            assert tuple(page["dpi"])==(300,300)


def test_fixed_native_reports_all_oversize_before_launch(tmp_path,library,monkeypatch):
    from system_core.mapinfo import service
    job=native_job(tmp_path,[1,133,161,20],native_dpi_mode="fixed",action="plan")
    data=job.run()
    assert data["status"]=="blocked" and data["blocked_sheets"]==[2,3]
    assert data["sheets"][1]["pixels"][0]<20000<data["sheets"][1]["device_pixels"][0]
    assert "2, 3" in (job.folder/"sheets.html").read_text(encoding="utf-8")
    from system_core.mapinfo.service import Job
    job.ctx.operation.parameters["action"]="export"
    job=Job(job.ctx)
    monkeypatch.setattr(service,"ps32",lambda:pytest.fail("unexpected launch"))
    with pytest.raises(ValueError,match="150 DPI.*2, 3"):
        job.run()
    assert not job.target.exists()


@pytest.mark.parametrize("choice,expected",[("125",125),("custom",175)])
def test_fixed_native_never_reduces_dpi(tmp_path,library,monkeypatch,choice,expected):
    from system_core.mapinfo import service
    job=native_job(tmp_path,[1],native_dpi_mode="fixed",native_dpi=choice,native_custom_dpi=175)
    job.plan()
    calls=[]
    def fail(batch,*size):
        calls.append(batch.grid.dpi)
        raise service.RenderFailure("0x8007000e")
    monkeypatch.setattr(service,"assemble",fail)
    with pytest.raises(RuntimeError,match=f"{expected} DPI"):
        job.export(job.sheets[0],tmp_path)
    assert calls==[expected]


def test_native_adaptive_ignores_hidden_fixed_choice(tmp_path,library):
    job=native_job(tmp_path,[1,140],action="plan",native_dpi="125")
    assert "native_dpi" not in job.p
    assert [s["render_dpi"] for s in job.run()["sheets"]]==[300,125]
