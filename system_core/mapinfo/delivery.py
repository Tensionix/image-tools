"""Independent derivatives of a single cropped source. Keep page coordinates in pixels."""
from __future__ import annotations

from dataclasses import dataclass
import math
from io import BytesIO
from pathlib import Path
import struct
import zlib

import numpy as np
from PIL import Image
import pikepdf as pk

from .queue import rectangle_pixels
from .stitch import allocate


@dataclass
class Page:
    pixels: np.ndarray
    dpi: tuple[float,float]
    key: tuple


def crop_box(w,h,variant,p,resolution):
    if variant.startswith("grid_"):
        rows,cols=int(p["rows"]),int(p["columns"])
        if w<cols or h<rows:
            raise ValueError("Grid exceeds sheet size")
        j,i=divmod(int(variant.split("_")[1])-1,cols)
        x,y=w*i//cols,h*j//rows
        return x,y,w*(i+1)//cols,h*(j+1)//rows
    elif variant.startswith("rect_"):
        x,y,c,r=rectangle_pixels(p,int(variant.split("_")[1])-1,resolution)
        if x+c>w or y+r>h:
            raise ValueError(f"{variant} outside cropped sheet {w} x {h}")
        return x,y,x+c,y+r
    return 0,0,w,h


def resize(a,w,h,work,check):
    sy,sx=a.shape[:2]
    dest=allocate(work,(h,w,a.shape[2]))
    # Include the Lanczos support outside each output band.
    scale=sy/h
    halo=math.ceil(3*max(1,scale))+2
    for y in range(0,h,128):
        check()
        end=min(h,y+128)
        low=max(0,int(y*scale)-halo)
        high=min(sy,math.ceil(end*scale)+halo)
        area=(0,y*scale-low,sx,min(high-low,end*scale-low))
        im=Image.fromarray(np.ascontiguousarray(a[low:high]))
        dest[y:end]=np.asarray(im.resize((w,end-y),Image.Resampling.LANCZOS,box=area))
    return dest


def native_label(p):
    return p.get("kind_input")=="wor" and p.get("export_mode")=="native" and p.get("native_label_300",False)


def dimensions(size,resolution,out,p):
    """Plan encoding from dimensions only, before allocating a derivative."""
    box=crop_box(*size,out.variant,p,resolution)
    x,y,right,bottom=box
    c,r=w,h=right-x,bottom-y
    dx,dy=resolution
    if out.variant=="roll":
        side=min(w,h) if p["side"]=="short" else max(w,h)
        dx=dy=25.4*side/float(p["roll_mm"])
    dpi=float(p.get(out.fmt+"_dpi") or 0)
    mode=p.get(out.fmt+"_mode","physical")
    if not dpi and out.variant!="roll" and native_label(p):
        dx=dy=300
    if dpi:
        if mode=="physical":
            nw,nh=max(1,round(w*dpi/dx)),max(1,round(h*dpi/dy))
            if nw*nh>8_000_000_000 or max(nw,nh)>400_000:
                raise ValueError("Requested pixel dimensions exceed the supported range")
            c,r=nw,nh
        elif out.variant=="roll" and abs(dx-dpi)>.01:
            raise ValueError("A fixed roll width and a different metadata-only DPI are incompatible")
        dx=dy=dpi
    if out.fmt=="ico":
        ratio=min(1.,256/max(c,r))
        c,r=max(1,round(c*ratio)),max(1,round(r*ratio))
    if out.fmt in ("jpg","pdf_screen") and max(r,c)>65500:
        raise ValueError("JPEG exceeds 65500 px. Choose a smaller derivative or lossless PNG/PDF.")
    if out.fmt=="webp" and max(r,c)>16383:
        raise ValueError("WebP exceeds 16383 px")
    if out.fmt in ("heic","heif","avif") and r*c>200_000_000:
        raise ValueError("HEIF/AVIF exceeds the in-memory encoder budget")
    if out.fmt.startswith("pdf") and max(c*72/dx,r*72/dy)>14400:
        raise ValueError("Page exceeds 14400 pt. Select a smaller print size.")
    return box,(c,r),(dx,dy)


def prepare(sheet,out,p,work,check,log):
    size=sheet.pixels.shape[1::-1]
    (x,y,right,bottom),(c,r),(dx,dy)=dimensions(size,sheet.dpi,out,p)
    a=sheet.pixels[y:bottom,x:right]
    h,w=a.shape[:2]
    if (w,h)!=(c,r):
        a=resize(a,c,r,work,check)
    log(f"{out.fmt} {out.variant}: {w}x{h} -> {c}x{r} px, {dx:.3f}x{dy:.3f} dpi, "
        f"{c*25.4/dx:.2f}x{r*25.4/dy:.2f} mm")
    return Page(a,(dx,dy),(*sheet.key,out.variant,c,r,dx,dy))


def png(page,path,check,level):
    a=page.pixels
    h,w,n=a.shape
    def chunk(tag,buf):
        f.write(struct.pack(">I",len(buf)))
        f.write(tag)
        f.write(buf)
        f.write(struct.pack(">I",zlib.crc32(buf,zlib.crc32(tag))))
    with path.open("xb") as f:
        f.write(b"\x89PNG\r\n\x1a\n")
        chunk(b"IHDR",struct.pack(">IIBBBBB",w,h,8,2 if n==3 else 6,0,0,0))
        chunk(b"pHYs",struct.pack(">IIB",*(round(d/.0254) for d in page.dpi),1))
        z=zlib.compressobj(int(level))
        for y in range(0,h,64):
            check()
            band=a[y:y+64]
            buf=np.empty((len(band),w*n+1),dtype="u1")
            buf[:,0]=0
            buf[:,1:]=band.reshape(len(band),-1)
            data=z.compress(buf)
            if data:
                chunk(b"IDAT",data)
        chunk(b"IDAT",z.flush())
        chunk(b"IEND",b"")
    with Image.open(path) as im:
        if im.size!=(w,h) or any(abs(u-v)>.02 for u,v in zip(im.info["dpi"],page.dpi)):
            raise ValueError("Invalid PNG size or DPI")
        im.verify()


def image(page,work,check,opaque):
    a=page.pixels
    h,w,n=a.shape
    if h*w<40_000_000:
        im=Image.fromarray(np.ascontiguousarray(a))
        if opaque and n==4:
            base=Image.new("RGB",(w,h),"white")
            base.paste(im,mask=im.getchannel("A"))
            return base
        return im
    if n==4 and not opaque and a.flags.c_contiguous:
        return Image.frombuffer("RGBA",(w,h),a,"raw","RGBA",0,1)
    data=allocate(work,(h,w,4))
    for y in range(0,h,64):
        check()
        src=a[y:y+64]
        dst=data[y:y+64]
        if n==4 and opaque:
            alpha=src[:,:,3:].astype("u2")
            dst[:,:,:3]=(src[:,:,:3]*alpha+255*(255-alpha)+127)//255
        else:
            dst[:,:,:3]=src[:,:,:3]
        dst[:,:,3]=src[:,:,3] if n==4 and not opaque else 255
    mode="RGBA" if n==4 and not opaque else "RGBX"
    return Image.frombuffer(mode,(w,h),data,"raw",mode,0,1)


class LocalSheets:
    """Lossless handoff between WOR acquisition and delivery, one decoded sheet at a time."""
    def __init__(self, work, check, level):
        self.work,self.check,self.level=work,check,level
        self.files=[]
        self.loaded=None
        self.current=None

    def append(self,page,label=None):
        path=self.work/f"source-{len(self.files)}.png"
        # Keep the render DPI for physical crops and margins, tag the file separately.
        tagged=Page(page.pixels,(label,label),page.key) if label else page
        png(tagged,path,self.check,self.level)
        self.files.append((path,page.dpi,page.key))

    def __getitem__(self,idx):
        if self.current!=idx:
            from .stitch import read_png
            path,dpi,key=self.files[idx]
            self.current=self.loaded=None
            self.loaded=Page(read_png(path,self.work,self.check),dpi,key)
            self.current=idx
        return self.loaded

    def original(self,out,params):
        if out.fmt=="png" and out.variant=="sheet":
            path,dpi,_=self.files[out.pages[0]]
            setting=float(params.get("png_dpi") or 0)
            if not setting or (not native_label(params) and all(d==setting for d in dpi)):
                return path
        return None


class Delivery:
    def __init__(self,p,work,check,log):
        self.p,self.work,self.check,self.log=p,work,check,log
        self.jpegs={}

    def encode_jpeg(self,page,q,file):
        with image(page,self.work,self.check,True) as im:
            im.save(file,format="JPEG",quality=q,dpi=tuple(round(d) for d in page.dpi))
        with Image.open(file) as im:
            if im.size!=tuple(page.pixels.shape[1::-1]):
                raise ValueError("JPEG dimensions changed")
            im.verify()

    def screen_bytes(self,page,q):
        if "jpg" in self.p.get("to",()):
            return self.jpeg(page,q).read_bytes()
        with BytesIO() as data:
            self.encode_jpeg(page,q,data)
            return data.getvalue()

    def jpeg(self,page,q):
        key=(*page.key,q)
        if key not in self.jpegs:
            file=self.work/f"jpeg-{len(self.jpegs)}.jpg"
            self.encode_jpeg(page,q,file)
            self.jpegs[key]=file
        return self.jpegs[key]

    def render(self,out,sheets,path):
        import shutil
        fmt=out.fmt
        q=int(self.p.get(fmt+"_quality",83))
        def pages():
            for idx in out.pages:
                self.check()
                yield prepare(sheets[idx],out,self.p,self.work,self.check,self.log)
        if fmt.startswith("pdf"):
            self.pdf(path,pages(),fmt=="pdf_screen",q)
            return
        page=next(pages())
        if fmt=="png":
            png(page,path,self.check,self.p.get("png_level",6))
        elif fmt=="jpg":
            shutil.copyfile(self.jpeg(page,q),path)
        else:
            if fmt in ("heif","heic"):
                import pillow_heif
                pillow_heif.register_heif_opener()
            opts={"quality":q}
            codec=fmt.upper()
            if fmt=="tiff":
                opts=dict(compression="tiff_adobe_deflate",dpi=page.dpi,big_tiff=page.pixels.size>3_500_000_000)
            if fmt in ("heif","heic"):
                codec="HEIF"
            with image(page,self.work,self.check,False) as im:
                if fmt=="ico":
                    opts=dict(sizes=[im.size])
                im.save(path,format=codec,**opts)
            with Image.open(path) as im:
                if im.size!=tuple(page.pixels.shape[1::-1]):
                    raise ValueError(f"{fmt} dimensions changed")
                im.verify()

    def pdf(self,path,pages,screen,q):
        expected=[]
        with pk.Pdf.new() as pdf:
            def stream(buf,w,h,codec,gray=False):
                return pdf.make_stream(buf,Type=pk.Name.XObject,Subtype=pk.Name.Image,
                    Width=w,Height=h,BitsPerComponent=8,Filter=codec,Interpolate=False,
                    ColorSpace=pk.Name.DeviceGray if gray else pk.Name.DeviceRGB)
            for page in pages:
                a=page.pixels
                h,w,n=a.shape
                sx,sy=(72/x for x in page.dpi)
                width,height=w*sx,h*sy
                pg=pdf.add_blank_page(page_size=(max(3,width),max(3,height)))
                pg.MediaBox=pk.Array([0,0,width,height])
                pg.Resources=pk.Dictionary(XObject=pk.Dictionary())
                commands=[]
                block=max(w,h) if screen else 3500
                for y in range(0,h,block):
                    for x in range(0,w,block):
                        self.check()
                        part=a[y:y+block,x:x+block]
                        r,c=part.shape[:2]
                        if screen:
                            obj=stream(self.screen_bytes(page,q),c,r,pk.Name.DCTDecode)
                        else:
                            obj=stream(zlib.compress(np.ascontiguousarray(part[:,:,:3]),5),c,r,pk.Name.FlateDecode)
                            if n==4 and part[:,:,3].min()<255:
                                obj.SMask=stream(zlib.compress(np.ascontiguousarray(part[:,:,3])),c,r,pk.Name.FlateDecode,True)
                        name=f"/I{len(commands)}"
                        pg.Resources.XObject[name]=obj
                        commands.append(f"q {c*sx:.6f} 0 0 {r*sy:.6f} {x*sx:.6f} {(h-y-r)*sy:.6f} cm {name} Do Q")
                pg.Contents=pdf.make_stream(("\n".join(commands)+"\n").encode("ascii"))
                expected.append((width,height,len(commands)))
            pdf.save(path)
        with pk.Pdf.open(path) as pdf:
            if len(pdf.pages)!=len(expected):
                raise ValueError("Incomplete PDF")
            for pg,(w,h,count) in zip(pdf.pages,expected):
                objects=pg.Resources.XObject
                if len(objects)!=count or abs(float(pg.MediaBox[2])-w)>.001 or abs(float(pg.MediaBox[3])-h)>.001:
                    raise ValueError("Incorrect PDF geometry")
                for name in objects:
                    if objects[name].Filter!=(pk.Name.DCTDecode if screen else pk.Name.FlateDecode):
                        raise ValueError("Wrong encoding in PDF")
