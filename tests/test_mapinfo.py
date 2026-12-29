from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace
import subprocess
import sys
import zlib

import numpy as np
import pikepdf
import pytest
from PIL import Image,ImageDraw

from system_core.core.manifest import load_manifest
from system_core.core import operation_model as model
from system_core.mapinfo import queue, workspace
from system_core.mapinfo.stitch import boundaries,join,SeamError,cut_path
from system_core.mapinfo.service import publish

ROOT=Path(__file__).resolve().parents[1]


def draw(path,color="navy"):
    path.parent.mkdir(parents=True,exist_ok=True)
    im=Image.new("RGB",(200,140),"white")
    g=ImageDraw.Draw(im)
    g.rectangle((20,10,179,129),fill=color,outline="black")
    g.line((25,15,174,124),fill="yellow",width=3)
    im.save(path,dpi=(300,300))
    return path


def plan(tmp_path,**changes):
    node=model.find_node(load_manifest(ROOT/"config/tool_manifest.yaml"),"mapinfo_export")
    vals=model.form_values(node,changes)
    return model.build_parameters(node,vals,tmp_path/"source",tmp_path/"target")


def call(tmp_path,ok=True,**values):
    params=tmp_path/"params.json"
    result=tmp_path/"out.json"
    params.write_text(json.dumps({"kind_input":"png",**values}),encoding="utf-8")
    run=subprocess.run([sys.executable,"-B",str(ROOT/"system_core/cli.py"),"run",
                        "--operation","mapinfo_export","--source",str(tmp_path/"source"),
                        "--target",str(tmp_path/"target"),"--params",str(params),"--result",str(result)],
                       cwd=ROOT,timeout=60,capture_output=True,encoding="utf8",errors="replace")
    assert (run.returncode==0)==ok,(run.stdout+run.stderr)[-2300:]
    return json.loads(result.read_text(encoding="utf-8"))


def test_default_mapinfo_outputs(tmp_path):
    assert plan(tmp_path)["to"]==["pdf_screen","png"]
    draw(tmp_path/"source/a.png")
    data=call(tmp_path)["data"]
    assert [o["format"] for o in data["outputs"]]==["pdf_screen","png"]
    assert data["parameters"]["pdf_screen_quality"]==83
    assert len(data["published"])==2
    pdf=next(Path(f) for f in data["published"] if f.endswith(".pdf"))
    with pikepdf.open(pdf) as doc:
        obj=doc.pages[0].Resources.XObject["/I0"]
        assert obj.Filter==pikepdf.Name.DCTDecode
        encoded=obj.read_raw_bytes()
    selected=call(tmp_path,to=["jpg"],jpg_quality=83)["data"]
    assert encoded==Path(selected["published"][0]).read_bytes()
    assert [o["format"] for o in selected["outputs"]]==["jpg"]


def test_folder_default_one_pdf_per_png(tmp_path):
    folder=tmp_path/"Генеральный план"
    draw(folder/"01.png")
    draw(folder/"02.png","red")
    data=call(tmp_path,folders=[str(folder)])["data"]
    outputs=[Path(f) for f in data["published"]]
    assert len(outputs)==4
    assert {f.name for f in outputs}=={"01.pdf","02.pdf","01.png","02.png"}
    for f in outputs:
        if f.suffix==".pdf":
            with pikepdf.open(f) as doc:
                assert len(doc.pages)==1


def test_explicit_queue(tmp_path,monkeypatch):
    folder=tmp_path/"Генеральный план"
    folder.mkdir()
    files=[folder/f"Карта {i}.WOR" for i in range(25)]
    for f in files:
        f.touch()
    entries=[files[i] for i in (18,3,7)]
    text="\r\n".join(f'"{p}"' for p in entries+entries)
    p=plan(tmp_path,source_mode="files",files=text)
    monkeypatch.setattr(queue,"walk",lambda *a:pytest.fail("unexpected scan"))
    assert [s.source for s in queue.collect(p,lambda _:1)]==entries
    assert [s.source for s in queue.collect(dict(p,order="2,1"),lambda _:1)]==[entries[1],entries[0]]
    with pytest.raises(ValueError):
        queue.collect(dict(p,files="  "),lambda _:1)


@pytest.mark.parametrize("recursive",[True,False])
@pytest.mark.parametrize("separate",[True,False])
def test_folder_roots(tmp_path,recursive,separate):
    roots=[tmp_path/p/"ГП" for p in ("А","Б")]
    for root in roots:
        for name in ("10","1","2","sub/2","nested/3"):
            draw(root/(name+".png"))
    p=plan(tmp_path,source_mode="folders",kind_input="png",folders=[str(x) for x in roots+[roots[0]/"sub"]],
           recursive=recursive,separate=separate,to=["png","jpg","pdf_print"],bundle="folders")
    sheets=queue.collect(p,lambda _:1)
    assert [s.stem for s in sheets[:3]]==["1","2","10"]
    assert len(sheets)==(10 if recursive else 7)
    assert sheets[-1].root==roots[0]/"sub"
    dest=queue.destinations(p,sheets)
    assert len(set(o.path for o in dest))==len(sheets)*2+3
    assert ("ГП (2)" in str([o.path for o in dest if o.fmt=="png"]))==separate


def test_no_overwrite(tmp_path):
    a=draw(tmp_path/"in/a.png")
    p=plan(tmp_path,kind_input="png",source_mode="files",files=[str(a)])
    with pytest.raises(ValueError):
        queue.collect(dict(p,output_path=str(a.parent/"out")),lambda _:1)
    b=draw(tmp_path/"target/a.png","red")
    old=b.read_bytes()
    with pytest.raises(FileExistsError):
        publish(a,b,b.parent,lambda:None)
    assert b.read_bytes()==old


def test_derivatives_and_pdf_bytes(tmp_path):
    a=draw(tmp_path/"source/А.png")
    result=call(tmp_path,to=["png","jpg","tiff","pdf_print","pdf_screen"],jpg_quality=78,pdf_screen_quality=78)["data"]
    assert len(result["published"])==5
    output={o["format"]:Path(o["path"]) for o in result["outputs"]}
    with Image.open(output["png"]) as im:
        assert im.size==(160,120)
        expected=Image.open(a).crop((20,10,180,130)).tobytes()
        assert im.tobytes()==expected
    for fmt in ("pdf_print","pdf_screen"):
        with pikepdf.open(output[fmt]) as doc:
            assert len(doc.pages)==1
            obj=doc.pages[0].Resources.XObject["/I0"]
            if fmt=="pdf_print":
                assert zlib.decompress(obj.read_raw_bytes())==expected
            else:
                assert obj.read_raw_bytes()==output["jpg"].read_bytes()
    assert (Path(result["report"])/"sheets.html").is_file()


def test_plan_proof_and_copies(tmp_path):
    src=draw(tmp_path/"source/test.png")
    assert call(tmp_path,action="plan")["data"]["status"]=="planned"
    info=call(tmp_path,action="proof")["data"]
    assert (Path(info["report"])/"0.png").exists()
    assert not (tmp_path/"target").exists()
    data=call(tmp_path,source_mode="files",files=[str(src)],variants=["sheet","grid","rect"],
              rectangles="2,3,40,50",columns=2,rows=1,png_dpi=150,to=["png","tiff"],tiff_dpi=100,tiff_mode="pixels")["data"]
    assert len(data["published"])==8
    for o in data["outputs"]:
        with Image.open(o["path"]) as im:
            w,h={"sheet":(160,120),"rect_01":(40,50)}.get(o["variant"],(80,120))
            assert im.size==((w//2,h//2) if o["format"]=="png" else (w,h))
    out=call(tmp_path,to=["png"],variants=["roll"],roll_mm=1050)["data"]["published"][0]
    with Image.open(out) as im:
        assert im.size==(160,120)
        assert abs(120*25.4/im.info["dpi"][0]-1050)<5
    before=set((tmp_path/"target").rglob("*"))
    call(tmp_path,False,variants=["sheet","rect"],rectangles="2,2,500,500")
    assert set((tmp_path/"target").rglob("*"))==before


def test_boundaries_and_junction(tmp_path):
    ref=np.random.default_rng(42).integers(0,255,(192,192,3),dtype="u1")
    g=workspace.Grid((1,1),(112,112),(0,80),(0,80),300)
    tiles={(i,j):ref[y:y+112,x:x+112].copy() for j,y in enumerate(g.ys) for i,x in enumerate(g.xs)}
    tiles[0,0][45:49,96]=0
    check=lambda:None
    paths=boundaries(tiles,g,192,192,check,lambda s:None)
    a=join(tiles,g,192,192,paths,tmp_path,check)
    assert np.array_equal(a[:40],ref[:40])
    assert np.array_equal(a[50:],ref[50:])
    with pytest.raises(SeamError):
        cut_path(np.ones((120,112),dtype=bool),check)


def test_multiple_layouts_default_all_and_manual(tmp_path):
    folder=tmp_path/"source"
    folder.mkdir()
    src=folder/"Зоны.wor"
    header='!Workspace\n!Version 700\n!Charset WindowsCyrillic\n'
    layouts=['Отчёт 1','Берёзовка','Тестовый вариант','Берёзовка','Лист: 5/А','']
    bodies=[f'Layout\nSet CoordSys Layout Units "in"\nCreate Rect (0,0) ({n},2)\n'
            f'Set Window FrontWindow() Title "{name}"\n' for n,name in enumerate(layouts,1)]
    src.write_bytes((header+''.join(bodies)).encode("cp1251"))
    doc=workspace.inspect_wor(src)
    def collect(**kw):
        p=plan(tmp_path,source_mode="header",**kw)
        return queue.collect(p,lambda _:len(doc.layouts),layout_title=lambda _,i:doc.title(i))
    assert not plan(tmp_path)["all_layouts"]
    assert [s.layout for s in collect()]==[1]
    assert [s.layout for s in collect(layouts="3, 1")]==[3,1]
    p=plan(tmp_path,source_mode="header",all_layouts=True,layouts="2",order="1")
    assert "layouts" not in p and "order" not in p
    sheets=collect(all_layouts=True,layouts="2",order="1")
    assert [s.layout for s in sheets]==list(range(1,7))
    assert [s.title for s in sheets]==layouts
    for s in sheets:
        path=tmp_path/"part.wor"
        doc.write(path,s.layout,300,0,0)
        part=workspace.inspect_wor(path)
        assert len(part.layouts)==1 and part.title(1)==s.title
        assert part.extent(1,300)==doc.extent(s.layout,300)
    outputs=queue.destinations(p,sheets)
    assert len(outputs)==12 and len({out.path for out in outputs})==12
    for ext in (".png",".pdf"):
        assert [out.path.stem for out in outputs if out.path.suffix==ext]==[
            "Зоны_Отчёт 1","Зоны_Берёзовка","Зоны_Тестовый вариант","Зоны_Берёзовка (2)",
            "Зоны_Лист_ 5_А","Зоны_Отчёт 06"]
    assert queue.report_name("Зоны",1,1,"Берёзовка")=="Зоны"
    png=plan(tmp_path,kind_input="png",all_layouts=True,order="1")
    assert "all_layouts" not in png and png["order"]=="1"


def test_layout_titles_keep_order_for_a_long_route(tmp_path):
    folder=tmp_path/"source"
    folder.mkdir()
    (folder/"Трасса.wor").touch()
    p=plan(tmp_path,source_mode="header",all_layouts=True)
    sheets=queue.collect(p,lambda _:50,layout_title=lambda _,i:f"Участок {i:02}")
    assert [s.stem for s in sheets]==[f"Трасса_Участок {n:02}" for n in range(1,51)]
    assert len(queue.destinations(p,sheets))==100


def test_classic_wor(tmp_path):
    src=tmp_path/"тест.wor"
    (tmp_path/"Город.tab").touch()
    text='!Workspace\n!Version 700\n!Charset WindowsCyrillic\nOpen Table "Город.tab" As city Interactive\nLayout\nSet CoordSys Layout Units "in"\nCreate Frame (1,1) (63.5,88.4)\n'
    src.write_bytes(text.encode("cp1251"))
    doc=workspace.inspect_wor(src)
    g=workspace.geometry(*doc.extent(1,600),600,"auto",33)
    assert (len(g.xs),len(g.ys),g.size)==(3,4,(14314,13747))
    dest=tmp_path/"copy.wor"
    doc.write(dest,1,600,13200,13200)
    assert "(-21.000000000,-21.000000000)" in dest.read_text("cp1251")
    assert src.read_bytes()==text.encode("cp1251")
    src.write_bytes((text+"Run Application \"other.mbx\"\n").encode("cp1251"))
    with pytest.raises(ValueError):
        workspace.inspect_wor(src)


def layout_file(tmp_path, body):
    src = tmp_path/"layout.wor"
    header = '!Workspace\n!Version 700\n!Charset WindowsCyrillic\nLayout\nSet CoordSys Layout Units "in"\n'
    src.write_bytes((header + body).encode("cp1251"))
    return src


@pytest.mark.parametrize("partial", [False, True])
def test_region_tile_moves_contours_and_only_the_region_center(tmp_path, partial):
    src = layout_file(tmp_path, """Create Frame (1,1) (5,4)
  Create Region  2
  5
(1,1)
(80,1)
(80,12)
(1,12)
(1,1)
  4
(3, 2)
(4, 3)
(4, 2)
(3, 2)
    Pen (15,1,0)
    Brush (2,16777215,6927206)
    Center (40.725,5.5)
  Create Text
    "Center (7,5)"
    (1,1) (2,2)
  Set Layout Ruler On
  Zoom 15 Center (30,20) Extents To Fit
""")
    original = src.read_bytes()
    doc = workspace.inspect_wor(src)
    assert doc.bounds_inches(1) == (80, 12)
    tile = tmp_path/"tile.wor"
    doc.write(tile, 1, 300, 9600, 600, partial=partial, correction=1)
    result = tile.read_text("cp1251")
    assert "Create Frame (-30.996666667,-1.000000000)" in result
    assert "(48.000000000,10.000000000)" in result
    assert result.count("(-29.000000000,0.000000000)") == 2
    assert "Center (8.725000000,3.500000000)" in result
    assert '"Center (7,5)"' in result
    assert "Zoom 25 Center (10,13) Extents To Fit" in result
    assert "Pen (15,1,0)\n    Brush (2,16777215,6927206)" in result
    assert src.read_bytes() == original


def test_multiple_regions_with_optional_center(tmp_path):
    src = layout_file(tmp_path, """Create Region 1
3
(1,1)
(3,1)
(2,3)
CREATE   REGION 1
3
(4,1)
(7,1)
(6,4)
  center ( 5 , 2 )
""")
    doc = workspace.inspect_wor(src)
    assert doc.bounds_inches(1) == (7, 4)
    tile = tmp_path/"tile.wor"
    doc.write(tile, 1, 200, 200, 0)
    assert "center (4.000000000,2.000000000)" in tile.read_text("cp1251")


@pytest.mark.parametrize("block", [
    "0", "1\n2\n(1,1)\n(2,2)", "1\n4\n(1,1)\n(2,2)\n(2,1)",
    "2\n3\n(1,1)\n(2,2)\n(2,1)", "1\n3\n(1,1)\n(bad,2)\n(2,1)",
    "1\n3\n(1,1)\n(2,2)\n(2,1)\n(1,1)", "1\n3\n(1,1)\n(2,2)\n(2,1)\nCenter (1,)",
])
def test_bad_region_rejected_during_inspection(tmp_path, block):
    with pytest.raises(ValueError, match="Create Region"):
        workspace.inspect_wor(layout_file(tmp_path, "Create Region " + block))


def test_region_does_not_allow_unknown_objects_or_commands(tmp_path):
    body = "Create Region 1\n3\n(1,1)\n(2,2)\n(2,1)\n"
    for extra, message in [("Create RegionX 1", "unsupported layout object"),
                           ('Run Application "other.mbx"', "unsupported command")]:
        with pytest.raises(ValueError, match=message):
            workspace.inspect_wor(layout_file(tmp_path, body + extra))


def test_off_page_point_and_rect_preserved_without_extending_bounds(tmp_path):
    src = layout_file(tmp_path, """Create Point (-0.25,-0.125)
    Symbol (35,0,12)
Create Rect (-32,5) (-21,40)
Create Rect (1,1) (5,4)
""")
    doc = workspace.inspect_wor(src)
    assert doc.bounds_inches(1) == (5, 4)
    tile = tmp_path/"tile.wor"
    doc.write(tile, 1, 300, 0, 0)
    assert "Create Point (-0.250000000,-0.125000000)" in tile.read_text("cp1251")
    assert tile.read_text("cp1251").count("Create Rect") == 2
    with pytest.raises(ValueError, match="origin"):
        workspace.inspect_wor(layout_file(tmp_path, "Create Rect (-1,1) (5,4)")).bounds_inches(1)


def test_wor_without_confirmation_keeps_workspace_checks(tmp_path):
    path=tmp_path/"source/a.wor"
    path.parent.mkdir()
    path.write_text('!Workspace\n!Version 700\n!Charset WindowsCyrillic\nLayout\nSet CoordSys Layout Units "in"\nCreate Frame (1,1) (3,4)\n')
    path.write_text(path.read_text()+'Run Application "other.mbx"\n')
    assert "unsupported command" in call(tmp_path,False,kind_input="wor")["message"]
    assert not (tmp_path/"target").exists()

def test_wor_legacy_arguments(tmp_path):
    from system_core.cli import read_values
    node=model.find_node(load_manifest(ROOT/"config/tool_manifest.yaml"),"mapinfo_export")
    assert "trusted" not in {model.field_id(f) for f in node.fields}
    preset=tmp_path/"params.json"
    preset.write_text('{"trusted":true,"action":"export"}')
    for args in [SimpleNamespace(params=preset,set=[]), SimpleNamespace(params=None,set=["trusted=true","action=export"])]:
        assert read_values(args,node)=={"action":"export"}



def test_codec_preflight(tmp_path,monkeypatch):
    from system_core.mapinfo import delivery
    from system_core.mapinfo.service import Job
    export=SimpleNamespace(p={},dpi=200)
    assert Job.period(export)==11
    export.p["period"]=17
    assert Job.period(export)==17
    out=SimpleNamespace(fmt="webp",variant="sheet")
    with pytest.raises(ValueError,match="WebP"):
        delivery.dimensions((23000,200),(300,300),out,{})
    out.fmt="pdf_screen"
    with pytest.raises(ValueError,match="JPEG"):
        delivery.dimensions((23000,200),(100,100),out,{"pdf_screen_dpi":300})
    out.variant="roll"
    _,size,dpi=delivery.dimensions((21000,29000),(600,600),out,{"side":"short","roll_mm":1050})
    assert size==(21000,29000) and dpi==(508,508)


def test_pdf_only_and_missing_dpi(tmp_path):
    src=tmp_path/"source/1.png"
    src.parent.mkdir()
    Image.new("RGB",(300,200),"orange").save(src)
    assert "missing DPI" in call(tmp_path,False)["message"]
    cfg=dict(to=["pdf_print"],fallback_dpi=150,trim=False)
    first,second=[call(tmp_path,**cfg)["data"] for _ in range(2)]
    assert first["published"]!=second["published"]
    assert len(list((tmp_path/"target").rglob("*.pdf")))==2
    assert not list((tmp_path/"target").rglob("*.png"))
    assert first["outputs"][0]["pages"][0]["mm"]==[50.8,33.87]


def test_cancel_during_publish(tmp_path):
    src=draw(tmp_path/"source/a.png")
    target=tmp_path/"target"
    target.mkdir()
    def cancel():
        raise InterruptedError()
    with pytest.raises(InterruptedError):
        publish(src,target/"a.png",target,cancel)
    assert not list(target.iterdir()) and src.exists()


def test_table_changes_and_missing_tables(tmp_path):
    wor=tmp_path/"test.wor"
    wor.write_text('!Workspace\n!Version 700\n!Charset WindowsCyrillic\nOpen Table "a.tab"\nLayout\nSet CoordSys Layout Units "in"\nCreate Frame (0,0) (5,8)\n')
    with pytest.raises(FileNotFoundError):
        workspace.inspect_wor(wor)
    tab=tmp_path/"a.tab"
    tab.write_text("first")
    doc=workspace.inspect_wor(wor)
    tab.write_text("changed")
    assert doc.dependencies!=workspace.inspect_wor(wor).dependencies


def test_centimetre_crops_and_pixel_compatibility(tmp_path):
    p=plan(tmp_path,variants=["rect"],rectangles_cm="0,25; 0,1; 0,5; 0,3")
    assert p["rect_unit"]=="cm"
    assert queue.rectangle_pixels(p,0,(254,508))==(25,20,50,60)
    p=plan(tmp_path,variants=["rect"],rectangles="2,3,40,50")
    assert p["rect_unit"]=="px" and queue.rectangle_pixels(p,0,(300,300))==(2,3,40,50)
    src=draw(tmp_path/"source/А.png")
    p=dict(variants=["rect"],rectangles_cm="0,1; 0,2; 0,5; 0,4\n0.6 0.2 0.4 0.4",to=["png"])
    data=call(tmp_path,**p)["data"]
    assert len(data["published"])==2
    with Image.open(src) as original:
        for path,box in zip(data["published"],[(32,34,91,81),(91,34,138,81)]):
            with Image.open(path) as im:
                assert im.tobytes()==original.crop(box).tobytes()
    data=call(tmp_path,**p,png_dpi=150,png_mode="physical")["data"]
    with Image.open(data["published"][0]) as im:
        assert im.size==(30,24)
    assert 'data-unit="cm"' in (Path(data["report"])/"sheets.html").read_text(encoding="utf-8")
    call(tmp_path,False,variants=["rect"],rectangles_cm="0; 0; 0,00001; 10")
    call(tmp_path,False,variants=["rect"],rectangles_cm="0; 0; 21; 29,7")


def test_centimetre_boundaries():
    p={"rect_unit":"cm","rectangles_cm":"0;0;1,27;2,54\n1,27;0;1,27;2,54"}
    assert queue.rectangle_pixels(p,0,(101,200))==(0,0,51,200)
    assert queue.rectangle_pixels(p,1,(101,200))==(51,0,50,200)
    for row in ("1;0;0;4","-1;1;2;3","0;0;4","1;2;3;NaN"):
        with pytest.raises(ValueError):
            queue.crop_rectangles(dict(p,rectangles_cm=row))


@pytest.mark.parametrize("channels",[3,4])
@pytest.mark.parametrize("margin",[0,0.65])
def test_smart_crop_matches_regular_command(channels,margin):
    import math
    from system_core.image_tools.pipeline import trim_white_border
    from system_core.mapinfo.stitch import content
    a=np.full((332,450,channels),255,dtype="u1")
    a[2,3,:3]=245
    a[101:253,164:343,2]=244
    a[127:131,200:280,:3]=0
    if channels==4:
        a[0,0]=[0,0,0,0]
        a[10,12]=[0,0,0,10]
        a[76,83]=[0,0,0,11]
        a[264,363]=[0,0,100,18]
    image=Image.fromarray(a)
    image.info["dpi"]=dpi=(150,300)
    expected=trim_white_border(image,10,margin)
    margins=tuple(math.ceil(margin/25.4*d) for d in dpi)
    x,y,r,b=content(a,lambda:None,margins,10,white=True)
    assert (r-x,b-y)==expected.size
    assert a[y:b,x:r].tobytes()==expected.tobytes()


def test_mapinfo_white_default_and_overrides(tmp_path):
    p=plan(tmp_path)
    assert p["trim"] and p["trim_mode"]=="white" and p["white_tolerance"]==10
    assert "tolerance" not in p
    src=draw(tmp_path/"source/test.png")
    with Image.open(src) as original:
        im=original.copy()
    im.putpixel((1,2),(250,248,245))
    im.save(src,dpi=(300,300))
    def crop(**params):
        job=call(tmp_path,to=["png"],**params)["data"]
        sheet=job["sheets"][0]
        with Image.open(job["published"][0]) as out:
            assert out.tobytes()==im.crop(sheet.get("crop_box")).tobytes()
        return sheet.get("crop_box")
    assert crop()==[20,10,180,130]
    assert crop(white_tolerance=0)==[1,2,180,130]
    assert crop(trim_mode="corner")==[1,2,180,130]
    assert crop(tolerance=0)==[1,2,180,130]
    assert crop(manual_frame="4,4,190,130",margin_mm=10)==[4,4,194,134]
    assert crop(trim=False) is None
    assert crop(margin_mm=0.1)==[18,8,182,132]
    assert not any(k in plan(tmp_path,trim=False) for k in ("trim_mode","white_tolerance","tolerance"))
