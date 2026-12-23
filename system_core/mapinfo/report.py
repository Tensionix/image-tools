"""Local read-only plan and a pixel-coordinate picker for the cropped proofs."""
import html
from pathlib import Path
import numpy as np
from PIL import Image

from .bridge import write_json


def proof(folder,idx,a):
    h,w=a.shape[:2]
    s=min(1.,1800/max(w,h))
    yy=np.linspace(0,h-1,max(1,round(h*s))).astype(int)
    xx=np.linspace(0,w-1,max(1,round(w*s))).astype(int)
    Image.fromarray(a[yy[:,None],xx]).save(folder/f"{idx}.png")


def write_report(folder,data):
    data["report"]=str(folder)
    escape=lambda obj:html.escape(str(obj))
    parts=['''<!doctype html><html lang="ru"><meta charset="utf-8"><title>MapInfo · Очередь листов</title>
<style>body{margin:28px auto;max-width:1050px;padding:0 20px;font:16px/1.5 Segoe UI,sans-serif;background:#14232e;color:#eef8fc;overflow-wrap:anywhere}section{border:1px solid #425864;border-radius:12px;padding:16px;margin:16px 0}b,h2{color:#7ee5c9}small{display:block;color:#bbcfd8}h2{font-size:19px}figure{position:relative;margin:10px 0;width:fit-content;max-width:100%}img{width:100%;max-width:100%;display:block;cursor:crosshair;touch-action:none}i{position:absolute;outline:2px solid #ec3867;pointer-events:none;background:#ec386720}textarea{width:95%;padding:10px;font:16px Consolas,monospace}</style><h1>MapInfo · Очередь листов</h1>''']
    p=data["parameters"]
    parts.append(f'<p>Листов · {len(data["sheets"])} 　Файлов в плане · {len(data["outputs"])} 　Создано · {len(data["published"])}</p>')
    parts.append('<p>Порядок можно изменить в поле «Выбор и порядок позиций». Используй номера из полного плана без фильтра.</p>')
    checks=[out["fgis"] for out in data["outputs"] if "fgis" in out]
    failed=sum(not item["ok"] for item in checks)
    if p.get("fgis_check"):
        status=f"прошли {len(checks)-failed} из {len(checks)}" if checks else "размер файла проверяется после записи"
        color="#ffcb78" if failed or not checks else "#7ee5c9"
        parts.append(f'<p><b style="color:{color}">ФГИС ТП · до 200 МБ · 300 DPI · {status}</b></p>')
    if "export_flags" in data:
        mode="Штатный экспорт MapInfo · до 20 000 px" if p.get("export_mode")=="native" else "Расширенный экспорт со сшиванием фрагментов"
        if p.get("export_mode")=="native":
            mode+=f' · фиксированный DPI · {data["fixed_dpi"]}' if "fixed_dpi" in data else " · адаптивный подбор DPI"
        parts.append(f'<p><b>{mode}</b></p>')
        if "block_reason" in data:
            parts.append(f'<p style="color:#ffcb78"><b>{escape(data["block_reason"])}</b></p>')
        label=" · ".join(dict.fromkeys(s["pen"]["label"] for s in data["sheets"]))
        flags=data["export_flags"]
        options=" · ".join(f"{key} {'✓' if code in flags else '—'}" for code,key in
                          (("internal","Прозрачность программой"),("rop","РОП"),("truecolor","True Color")))
        parts.append(f'<p>Процессы MapInfo · до {data.get("processes",1)}　Стили линий · {escape(label)} · {options}</p>')
    if p.get("trim"):
        if p.get("manual_frame","").strip():
            crop="Рамка вручную"
        elif p.get("trim_mode","white")=="white":
            crop=f'Умный кроп белого · допуск {p.get("white_tolerance",10)} · отступ {p["margin_mm"]} мм'
        else:
            crop=f'По цвету угла · допуск {p.get("tolerance",0)} · отступ {p["margin_mm"]} мм'
        parts.append(f'<p>Обрезка · {escape(crop)}</p>')
    for idx,s in enumerate(data["sheets"]):
        w,h=s.get("cropped_pixels",s["pixels"])
        dx,dy=s["dpi"]
        title = " · " + escape(s["layout_title"]) if s.get("layout_title") else ""
        parts.append(f'<section><h2>{idx+1}. {escape(Path(s["file"]).name)} · отчёт {s["layout"]}{title}</h2><small>{escape(s["file"])}</small>')
        parts.append(f'<p>{w} × {h} px · {dx:g} × {dy:g} DPI · {25.4*w/dx:.1f} × {25.4*h/dy:.1f} мм · сетка {s["grid"][0]} × {s["grid"][1]}</p>')
        if p.get("export_mode")=="native":
            if "warning" in s:
                parts.append(f'<p style="color:#ffcb78">{escape(s["warning"])}</p>')
            attempts=" → ".join(map(str,s.get("attempted_dpi",[dx])))
            device=" × ".join(map(str,s["device_pixels"]))
            parts.append(f'<p>Окно MapInfo · {device} px · экспорт {attempts} DPI · единым листом</p>')
            if p.get("native_label_300",False):
                parts.append('<p>Для ФГИС ТП · метка 300 DPI · сохраняем пиксели. Для рулона и явно заданного DPI действуют параметры выдачи.</p>')
                if dx!=300:
                    parts.append(f'<p><b>Масштаб изображения изменится</b> · при 300 DPI {w*25.4/300:.1f} × {h*25.4/300:.1f} мм</p>')
        if (style:=s.get("pen")):
            note=" · по умолчанию" if style["fallback"] else ""
            if not style["sha256"]:
                note+=" · нет библиотеки"
            parts.append(f'<p><b>Стиль линий · {escape(style["label"])}{note}</b> {escape(style["classifier"])}</p>')
        if "cropped_pixels" not in s:
            parts.append('<small>Расчёт до обрезки. Окончательный размер определяется по пикселям.</small>')
        for fmt in p["to"]:
            dpi=p.get(fmt+"_dpi")
            if dpi and (float(dpi)!=dx or float(dpi)!=dy):
                keep=p.get(fmt+"_mode")=="pixels"
                c,r=(w,h) if keep else (round(w*float(dpi)/dx),round(h*float(dpi)/dy))
                tag="Сохраняем пиксели · Масштаб изображения изменится" if keep else "Изменяем размер в пикселях"
                parts.append(f'<p><b>{escape(fmt.upper())} · Меняем DPI · {tag}</b><br>{c} × {r} px · {float(dpi):g} DPI · {25.4*c/float(dpi):.1f} × {25.4*r/float(dpi):.1f} мм</p>')
        if "roll" in p["variants"]:
            new=25.4*(min(w,h) if p["side"]=="short" else max(w,h))/float(p["roll_mm"])
            parts.append(f'<p>Рулон · {new:.2f} DPI · {25.4*w/new:.1f} × {25.4*h/new:.1f} мм · Сохраняем пиксели</p>')
        if (folder/f"{idx}.png").exists():
            unit=p.get("rect_unit","cm")
            unit="px" if unit=="px" else "cm"
            parts.append(f'''<p>Выдели область мышью. Скопируй строки в поле вырезок с теми же единицами. Для ручной рамки выбери пиксели на листе без обрезки.</p>
<label>Координаты <select aria-label="Единицы координат"><option value="cm">см</option><option value="px">пиксели</option></select></label>
<figure><img draggable="false" alt="Лист {idx+1}" src="{idx}.png" data-w="{w}" data-h="{h}" data-dx="{dx}" data-dy="{dy}" data-unit="{unit}"></figure>
<textarea rows="3" aria-label="Координаты вырезок" readonly></textarea><button type="button">Сбросить области</button>''')
        parts.append("</section>")
    parts.append("<h2>Пути выдачи</h2><ol>")
    for out in data["outputs"]:
        parts.append(f'<li>{escape(out["path"])}')
        if (result:=out.get("fgis")):
            color="#7ee5c9" if result["ok"] else "#ffcb78"
            note="✓ 300 DPI" if result["ok"] else " / ".join(result["issues"])
            parts.append(f'<b style="color:{color}"> · ФГИС ТП · {result["bytes"]/1e6:.2f} МБ · {escape(note)}</b>')
        for num,page in zip(out["sheets"],out["pages"]):
            if "warning" in page:
                parts.append(f'<small style="color:#ffcb78">{escape(page["warning"])}</small>')
                continue
            w,h=page["pixels"]
            mw,mh=page["mm"]
            note=escape(page.get("note",""))
            parts.append(f'<small>Лист {num} · {w} × {h} px · {mw:g} × {mh:g} мм · {page["dpi"][0]:g} DPI {note}</small>')
        parts.append('</li>')
    parts.append(r'''</ol><script>
for(const img of document.images){
 const fig=img.parentNode,box=fig.nextElementSibling;
 const units=fig.previousElementSibling.querySelector("select"),cuts=[];
 units.value=img.dataset.unit;
 function showCuts(){
   const cm=(n,i)=>String(+(n*2.54/(i%2?img.dataset.dy:img.dataset.dx)).toFixed(7)).replace(".",",");
   box.value=cuts.map(v=>units.value==="cm"?v.map(cm).join("; "):v.join(", ")).join("\n");
 }
 units.onchange=showCuts;
 let start,rect;
 const xy=e=>{const b=img.getBoundingClientRect();return [Math.max(0,Math.min(1,(e.clientX-b.left)/b.width)),Math.max(0,Math.min(1,(e.clientY-b.top)/b.height))]};
 img.onpointerdown=e=>{img.setPointerCapture(e.pointerId);start=xy(e);rect=document.createElement("i");fig.append(rect)};
 function move(e){const [x,y]=xy(e),[a,b]=start;const v=[Math.min(x,a),Math.min(y,b),Math.abs(x-a),Math.abs(y-b)];
 ["left","top","width","height"].forEach((key,i)=>rect.style[key]=v[i]*100+"%");
 const l=Math.floor(v[0]*img.dataset.w),t=Math.floor(v[1]*img.dataset.h);
 return [l,t,Math.min(+img.dataset.w,Math.ceil(Math.max(x,a)*img.dataset.w))-l,Math.min(+img.dataset.h,Math.ceil(Math.max(y,b)*img.dataset.h))-t]}
 img.onpointermove=e=>{if(start)move(e)};
 img.onpointerup=e=>{
   if(!start)return;
   const v=move(e);start=null;
   if(!v[2]||!v[3]){rect.remove();return}
   cuts.push(v);showCuts()
 };
 img.onpointercancel=()=>{start=null;rect?.remove()};
 box.nextElementSibling.onclick=()=>{cuts.length=0;showCuts();fig.querySelectorAll("i").forEach(i=>i.remove())}
}
</script></html>''')
    (folder/"sheets.html").write_text("\n".join(parts),encoding="utf-8")
    write_json(folder/"summary.json",dict(kind="sheet_plan",sheets=len(data["sheets"]),
               fgis_total=len(checks),fgis_failed=failed,files=len(data["outputs"]),published=len(data["published"]),report="sheets.html"))
