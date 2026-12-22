"""Disk-backed RGB tiles, bounded overlap comparison and verified cut lines."""
from __future__ import annotations

import tempfile

import numpy as np
from PIL import Image


class SeamError(ValueError):
    pass


def allocate(work, shape):
    # Windows retains a mapped delete-on-close file until its last view closes.
    # Place it outside the job directory so its cleanup cannot race those views.
    with tempfile.TemporaryFile(dir=work.parent) as file:
        return np.memmap(file,dtype="u1",mode="w+",shape=shape)


def read_png(path,work,check):
    with Image.open(path) as im:
        if im.format!="PNG":
            raise ValueError(f"{path.name}: expected PNG")
        w,h=im.size
        mode="RGBA" if "A" in im.mode or "transparency" in im.info else "RGB"
        if im.mode.startswith(("I","F")):
            raise ValueError("16-bit PNG requires a high bit-depth workflow")
        if w*h>125_000_000 and im.mode in ("RGB","RGBA"):
            buf=allocate(work,(h,w,4))
            im.im=Image.core.map_buffer(buf,(w,h),"raw",0,(im.mode,4*w,1))
        arr=allocate(work,(h,w,len(mode)))
        im.load()
        for y in range(0,h,128):
            check()
            band=im.crop((0,y,w,min(h,y+128)))
            arr[y:y+128]=np.asarray(band if band.mode==mode else band.convert(mode))
        return arr


def content(a,check,margin=0,tolerance=0,*,white=False):
    """Match the white-crop RGB threshold in bounded strips, keeping source pixels intact."""
    h,w=a.shape[:2]
    mx,my=margin if isinstance(margin,tuple) else (margin,margin)
    bg=a[0,0].astype("i2")
    x0,y0,x1,y1=w,h,0,0
    for y in range(0,h,128):
        check()
        band=a[y:y+128]
        if white:
            # At least one RGB channel must differ from white by more than tolerance.
            # For RGBA, compare against the appearance on white, without flattening the output.
            mask=np.zeros(band.shape[:2],dtype=bool)
            for i in range(3):
                channel=band[:,:,i]
                if band.shape[2]==4:
                    delta=(255-channel).astype("u2")*band[:,:,3]
                    mask|=delta>=255*tolerance+128
                else:
                    mask|=channel<255-tolerance
        elif len(bg)==4 and bg[-1]==0:
            mask=band[:,:,3]>tolerance
        else:
            mask=np.zeros(band.shape[:2],dtype=bool)
            for i,c in enumerate(bg):
                channel=band[:,:,i]
                mask|=(channel<c-tolerance)|(channel>c+tolerance)
        cols=np.flatnonzero(mask.any(0))
        if cols.size:
            rows=np.flatnonzero(mask.any(1))
            x0=min(x0,int(cols[0]))
            x1=max(x1,int(cols[-1])+1)
            y0=min(y0,y+int(rows[0]))
            y1=max(y1,y+int(rows[-1])+1)
    if x0>=x1:
        raise ValueError("Blank sheet: no foreground pixels found")
    return max(0,x0-mx),max(0,y0-my),min(w,x1+mx),min(h,y1+my)


def cut_path(diff,check,*,bend=False):
    """Minimum-cost connected path with a hard equality constraint on both sides."""
    h,width=diff.shape
    if width<8:
        raise SeamError("Insufficient overlap")
    margin=max(2,width//6)
    if not diff[:,width//2-1:width//2+1].any():
        return np.full(h,width//2,dtype="i4")
    w=width-2*margin
    hist=np.zeros((h,w),dtype="i1")
    vals=np.zeros(w,dtype="i4")
    inf=100_000_000
    center=abs(np.arange(w,dtype="i4")-w//2)//max(1,w//16)
    for start in range(0,h,256):
        check()
        rows=diff[start:start+256]
        costs=np.zeros((len(rows),w),dtype="i4")
        for radius,weight in ((3,150),(9,2)):
            for delta in range(-min(radius,margin),min(radius,margin)):
                costs+=rows[:,margin+delta:margin+delta+w]*np.int32(weight)
        for k,cost in enumerate(costs):
            y=start+k
            prev=vals+18
            best=vals.copy()
            hist[y,1:][prev[:-1]<best[1:]]=-1
            np.minimum(best[1:],prev[:-1],out=best[1:])
            hist[y,:-1][prev[1:]<best[:-1]]=1
            np.minimum(best[:-1],prev[1:],out=best[:-1])
            if bend:
                # A two-pixel diagonal is still covered by the two matching
                # samples on each scanline. Never cross a wider gap.
                prev=vals+60
                hist[y,2:][prev[:-2]<best[2:]]=-2
                np.minimum(best[2:],prev[:-2],out=best[2:])
                hist[y,:-2][prev[2:]<best[:-2]]=2
                np.minimum(best[:-2],prev[2:],out=best[:-2])
            vals=best+cost+center
            vals[(best>=inf)|rows[k,margin-1:margin+w-1]|rows[k,margin:margin+w]]=inf
            cheapest=vals.min()
            if cheapest>=inf:
                raise SeamError(f"No continuous exact seam at position {y}")
            vals[vals<inf]-=cheapest
    pos=np.empty(h,dtype="i4")
    k=int(vals.argmin())
    for y in range(h-1,-1,-1):
        pos[y]=k+margin
        k+=int(hist[y,k])
    idx=np.arange(h)
    if diff[idx,pos-1].any() or diff[idx,pos].any():
        raise SeamError("Seam verification failed")
    return pos


def strip(tiles,grid,axis,k,length,check):
    along=(grid.ys,grid.xs)[axis]
    across=(grid.xs,grid.ys)[axis]
    w=grid.size[axis]-(across[k+1]-across[k])
    pad=max(0,(w-min(2400,90_000_000//length))//2)
    d=np.zeros((length,w-2*pad),dtype=bool)
    for j,start in enumerate(along):
        if start>=length:
            break
        a,b=(tiles[k,j],tiles[k+1,j]) if not axis else (tiles[j,k].transpose(1,0,2),tiles[j,k+1].transpose(1,0,2))
        end=min(length-start,len(a))
        for t in range(0,end,256):
            check()
            sl=slice(t,min(end,t+256))
            left=a[sl,a.shape[1]-w+pad:a.shape[1]-pad]
            right=b[sl,pad:w-pad]
            d[start+t:start+sl.stop]|=np.any(left!=right,axis=2)
    return d,across[k+1]+pad


def edge_steps(tiles,g,axis,i,start,shape):
    """Allow a 1px staircase only on an isolated black hairline at the paper edge.

    A sloping outer frame is clipped/rounded independently by the MapInfo driver.
    Both tiles must be pure white with exactly one solid black pixel per sample,
    in a constant row on either side across the entire overlap under test.
    """
    length,span=shape
    if length < 32:
        return []
    along=(g.ys,g.xs)[axis]
    across=(g.xs,g.ys)[axis]
    steps=[]
    for first,j in ((0,0),(length-12,len(along)-1)):
        rows=[]
        for side in (i,i+1):
            t=tiles[side,j] if not axis else tiles[j,side].transpose(1,0,2)
            y,x=first-along[j],start-across[side]
            a=t[y:y+12,x:x+span]
            if a.shape!=(12,span,3) or not np.all(a==a[:,:1]):
                break
            v=a[:,0]
            black=np.flatnonzero((v==0).all(axis=1))
            if len(black)!=1 or not np.all(np.delete(v,black,axis=0)==255):
                break
            rows.append(first+int(black[0]))
        if len(rows)==2 and abs(rows[0]-rows[1])==1:
            steps.extend(rows)
    return steps


def fill_steps(tiles,g,axis,i,start,shape,candidates):
    """Recognise only a single pixel of rounding on a straight two-colour boundary.

    The same two flat colours must meet on both tiles for the entire strip.
    No line, pattern, third colour or gap is allowed inside the guard band.
    """
    length,span=shape
    if len(candidates)>24 or span<2:
        return []
    along=(g.ys,g.xs)[axis]
    across=(g.xs,g.ys)[axis]
    steps=[]
    for y in candidates:
        if y<6 or y+6>=length:
            continue
        colors=set()
        for j,origin in enumerate(along):
            a=max(y-5-origin,0)
            b=min(y+6-origin,g.size[1-axis])
            if a>=b:
                continue
            if b-a!=11:
                break
            for side in (i,i+1):
                tile=tiles[side,j] if not axis else tiles[j,side].transpose(1,0,2)
                x=start-across[side]
                v=tile[a:b,x:x+span]
                if v.shape!=(11,span,3) or not np.all(v==v[:,:1]):
                    break
                first,last=tuple(v[0,0]),tuple(v[-1,0])
                if first==last or not np.all(v[:5]==first) or not np.all(v[6:]==last):
                    break
                mid=tuple(v[5,0])
                if mid not in (first,last):
                    break
                colors.add((first,last,mid))
            else:
                continue
            break
        else:
            if len(colors)==2 and len({c[:2] for c in colors})==1:
                steps.append(int(y))
    return steps


def boundaries(tiles,g,width,height,check,log):
    paths=[]
    for axis,positions in enumerate((g.xs,g.ys)):
        cuts=[]
        for i in range(len(positions)-1):
            diff,start=strip(tiles,g,axis,i,(height,width)[axis],check)
            steps=edge_steps(tiles,g,axis,i,start,diff.shape)
            if steps:
                log(f"{'XY'[axis]} seam {i+1}: outer black frame, verified 1 px diagonal at {steps}")
                diff[steps]=False
            rounding=fill_steps(tiles,g,axis,i,start,diff.shape,np.flatnonzero(diff.all(axis=1)))
            if rounding:
                log(f"{'XY'[axis]} seam {i+1}: flat fill boundary, verified 1 px diagonal at {rounding}")
                diff[rounding]=False
            try:
                line=cut_path(diff,check,bend=True)
            except SeamError as exc:
                raise SeamError(f"{'XY'[axis]} seam {i+1}: {exc}") from exc
            cuts.append(line+start)
            log(f"{'XY'[axis]} seam {i+1}: overlap differences {int(diff.sum())}, cut differences 0 outside verified steps")
        paths.append(cuts)
    return paths


def join(tiles,g,width,height,paths,work,check):
    xs,ys=paths
    if not xs and not ys:
        return tiles[0,0][:height,:width]
    a=allocate(work,(height,width,3))
    for j,y0 in enumerate(g.ys):
        for i,x0 in enumerate(g.xs):
            tile=tiles[i,j]
            x1=min(width,x0+g.size[0])
            y1=min(height,y0+g.size[1])
            top=ys[j-1][x0:x1] if j else None
            bottom=ys[j][x0:x1] if j<len(ys) else None
            lo=int(top.min()) if top is not None else y0
            hi=int(bottom.max()) if bottom is not None else y1
            solid0=int(top.max()) if top is not None else lo
            solid1=int(bottom.min()) if bottom is not None else hi
            for y in range(lo,hi):
                if y%128==0:
                    check()
                left=int(xs[i-1][y]) if i else x0
                right=int(xs[i][y]) if i<len(xs) else x1
                src=tile[y-y0,left-x0:right-x0]
                dst=a[y,left:right]
                if solid0<=y<solid1:
                    dst[:]=src
                else:
                    section=slice(left-x0,right-x0)
                    mask=top[section]<=y if y<solid0 else bottom[section]>y
                    np.copyto(dst,src,where=mask[:,None])
    verify(a,tiles,g,paths,check)
    return a


def verify(a,tiles,g,paths,check):
    xs,ys=paths
    for axis,lines in enumerate(paths):
        for idx,line in enumerate(lines):
            # Recheck both neighbours at the actual cut, including the frame.
            steps=edge_steps(tiles,g,axis,idx,int(line.min())-1,(len(line),int(line.max()-line.min())+2))
            for off in (-1,0):
                check()
                t=np.arange(len(line))
                x,y=(line+off,t) if not axis else (t,line+off)
                actual=a[y,x]
                other=sum((q[x if not axis else y]<=(y if not axis else x) for q in (ys if not axis else xs)),
                          np.zeros_like(t))
                for k in range(len(g.ys if not axis else g.xs)):
                    sel=other==k
                    for side in (idx,idx+1):
                        i,j=(side,k) if not axis else (k,side)
                        ref=tiles[i,j][y[sel]-g.ys[j],x[sel]-g.xs[i]]
                        mismatch=np.any(ref!=actual[sel],axis=1)
                        if mismatch.any():
                            expected=idx if off==-1 else idx+1
                            bad=t[sel][mismatch]
                            if side!=expected and not np.isin(bad,steps).all():
                                steps.extend(fill_steps(tiles,g,axis,idx,int(line.min())-1,
                                    (len(line),int(line.max()-line.min())+2),bad))
                            if side==expected or not np.isin(bad,steps).all():
                                raise SeamError("Assembled raster failed RGB verification")




def alignment(tiles,g,col):
    # Vote across subwindows. Flat areas and phase changes in repeating fills
    # should never force a geometry adjustment by themselves.
    w=g.size[0]-g.xs[col]+g.xs[col-1]
    votes=[]
    for j in range(len(g.ys)):
        a,b=tiles[col-1,j][:,-w:],tiles[col,j][:,:w]
        for y in range(0,len(a),512):
            left=a[y:y+512:4,6:-6:3]
            counts=[int(np.count_nonzero(np.any(left!=b[y:y+512:4,6-d:-6-d:3],axis=2))) for d in (-1,0,1)]
            if counts[1]>=35 and min(counts)<.3*counts[1]:
                votes.append(int(np.argmin(counts))-1)
    if len(votes)>=3 and abs(sum(votes))>.75*len(votes):
        return 1 if sum(votes)>0 else -1
    return 0


def assemble(batch,width,height):
    g=batch.grid
    requests=[(i,j,0) for j in range(len(g.ys)) for i in range(len(g.xs))]
    files=batch.fetch(requests)
    if g.count==1:
        # No seam analysis or second full-size raster for a single device surface.
        return read_png(files[0,0],batch.work,batch.check)[:height,:width]
    tiles={idx:read_png(path,batch.work,batch.check) for idx,path in files.items()}
    for col in range(1,len(g.xs)):
        dx=alignment(tiles,g,col)
        if not dx:
            continue
        batch.ctx.log(f"Checking a measured {dx:+d} px frame correction for column {col+1}")
        old,start=strip(tiles,g,0,col-1,height,batch.check)
        changed=batch.fetch([(col,j,dx) for j in range(len(g.ys))])
        trial=tiles.copy()
        for idx,path in changed.items():
            trial[idx]=read_png(path,batch.work,batch.check)
        fresh,_=strip(trial,g,0,col-1,height,batch.check)
        if fresh.sum()<old.sum()*.85:
            tiles=trial
            batch.ctx.log(f"Column {col+1}: overlap differences {old.sum()} -> {fresh.sum()}")
    paths=boundaries(tiles,g,width,height,batch.check,batch.ctx.log)
    return join(tiles,g,width,height,paths,batch.work,batch.check)
