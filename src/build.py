"""Run python src/build.py in .work/venv. An optional MOV path overrides the Desktop recording."""
from pathlib import Path
from io import BytesIO
import sys, subprocess, base64, json, wave, array
import imageio_ffmpeg
from mido import MidiFile, MidiTrack, Message, MetaMessage
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.pagesizes import A4
from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.graphics import renderPDF, renderSVG
from reportlab.graphics.shapes import Drawing, Group, Ellipse, Line, Path as ShapePath

src = Path(__file__).resolve().parent
out = src.parent
title = "Fluorescent Adolescent — Nick O’Malley’s bass line"
pdf_path = out / "output/pdf/Fluorescent-Adolescent-Bass-Tab.pdf"
score_path = pdf_path.with_name("Fluorescent-Adolescent-Bass-Sheet-Music.pdf")
combined_path = pdf_path.with_name("Fluorescent-Adolescent-Bass-Combined.pdf")
video_path = out / "Fluorescent-Adolescent-Jack-Hands.mp4"
mid_path = out / "Fluorescent-Adolescent-Bass.mid"
pdf_path.parent.mkdir(parents=True, exist_ok=True)

# Each tuple is the eighth-note slot, string and fret, MOV onset in milliseconds,
# sounding length in milliseconds and attack velocity. G6 slides down two frets.
bars = [
    [(0,"E0",1184,359,108),(2,"D2",1674,339,109),(4,"E0",2164,222,93),
     (5,"E2",2400,233,112),(6,"E4",2654,211,91),(7,"A2",2894,220,94)],
    [(0,"A4",3130,248,102),(2,"G6",3598,299,113),(4,"A4",4088,236,103),
     (5,"G6",4332,256,99),(6,"A2",4593,219,58),(7,"G4",4830,207,100)],
    [(0,"E4",5114,262,100),(2,"E2",5578,301,110),(4,"E2",6066,213,94),
     (5,"E2",6302,213,98),(6,"E2",6544,231,111),(7,"A4",6808,213,87)],
    [(0,"A2",7042,276,106),(2,"G4",7508,273,106),(4,"A2",8004,382,102),
     (5,"G4",8188,212,76),(6,"E4",8468,229,98),(7,"E2",8724,214,99)],
    [(0,"E0",8966,342,108),(2,"D2",9466,306,113),(4,"E0",9922,227,96),
     (5,"E2",10176,213,102),(6,"E4",10414,215,88),(7,"A2",10654,219,94)],
    [(0,"A4",10894,289,101),(2,"G6",11372,308,112),(4,"A4",11824,219,96),
     (5,"G6",12070,233,102),(6,"A2",12308,220,89),(7,"G4",12546,194,100)],
    [(0,"E4",12792,296,82),(2,"E2",13290,261,95),(4,"E2",13738,227,106),
     (5,"E2",13988,164,90),(6,"E2",14224,217,101),(7,"A4",14458,220,98)],
    [(0,"A2",14706,272,102),(2,"G4",15168,269,110),(4,"A2",15636,369,95),
     (5,"G4",15884,212,105),(6,"E4",16130,223,103),(7,"E2",16394,215,91)],
    [(0,"E0",16632,401,117)]
]
t0 = bars[0][0][2]
times = [b[0][2]-t0 for b in bars]
ppq = 960
tuning = dict(E=28,A=33,D=38,G=43)
def pitch(fret):
    return tuning[fret[0]] + int(fret[1:])

def build_midi():
    midi = MidiFile(type=0,ticks_per_beat=ppq,charset='utf-8')
    track = MidiTrack()
    midi.tracks.append(track)
    events = []
    def add(t,kind,**kw):
        ev = MetaMessage if kind in ("track_name","set_tempo","time_signature","marker","end_of_track") else Message
        events.append((t,ev(kind,**kw)))
    add(0,'track_name',name=title)
    add(0,'time_signature',numerator=4,denominator=4)
    add(0,'program_change',program=36)
    # Set pitch bend range via RPN 0, then deselect.
    for cc,value in [(101,0),(100,0),(6,2),(38,0),(101,127),(100,127)]:
        add(0,'control_change',control=cc,value=value)
    for n,bar in enumerate(bars):
        start = 4*ppq*n
        if n<8:
            bpm_us = (times[n+1]-times[n])*250
            add(start,'set_tempo',tempo=bpm_us)
        if n in (0,4,8):
            add(start,'marker',text={0:'First pass',4:'Second pass',8:'Final E'}[n])
        def tick(t):
            return start+round((t-bar[0][2])*1000*ppq/bpm_us)
        for slot,fret,ms,length,velocity in bar:
            key = pitch(fret)
            add(tick(ms),'note_on',note=key,velocity=velocity)
            if slot==5 and fret=='G6':
                # The upper B is the end of the slide. No new attack on that string.
                landing = ms+length-13
                for i in range(17):
                    add(tick(landing-96+i*6),'pitchwheel',pitch=-512*i)
                # End the sliding voice before striking the A string on the same channel.
                add(tick(ms+length+1),'pitchwheel',pitch=0)
            add(tick(ms+length),'note_off',note=key,velocity=0)
    add(ppq*33,'end_of_track')
    last=0
    for at,event in sorted(events,key=lambda e:e[0]):
        track.append(event.copy(time=at-last))
        last=at
    midi.save(mid_path)

staff_y={28:50,30:45,32:40,35:30,37:25,40:15,47:-5,49:-10}

def engraving(index):
    """Shared vector artwork. Staff steps are measured from A3 downwards."""
    header = index < 0
    width = (96 if index == -1 else 76) if header else (52 if index == 8 else 208)
    drawing = Drawing(width, 104)
    ink = HexColor('#20211e')
    def line(x,y,u,v,weight=1):
        drawing.add(Line(x,74-y,u,74-v,strokeColor=ink,strokeWidth=weight))
    def shape(commands):
        path=ShapePath(fillColor=ink,strokeColor=None)
        for pts in commands:
            coords=[v if i%2==0 else 74-v for i,v in enumerate(pts)]
            (path.moveTo if pts is commands[0] else path.lineTo if len(pts)==2 else path.curveTo)(*coords)
        path.closePath()
        drawing.add(path)
    def oval(x,y,rx,ry,angle=0):
        group=Group()
        group.translate(x,74-y)
        group.rotate(angle)
        group.add(Ellipse(0,0,rx,ry,fillColor=ink,strokeColor=None))
        drawing.add(group)
    for y in range(0,41,10):
        line(0,y,width,y,.85)
    if header:
        line(0,0,0,40,1.2)
        # Bass clef, then F sharp, C sharp, G sharp and D sharp.
        shape([(6,10),(6,-4,28,-5,28,10),(28,21,15,30,4,34),
               (16,26,22,19,22,10),(22,-1,10,-2,8,9)])
        oval(10,10,4,4)
        for y in (5,15): oval(33,y,1.8,1.8)
        for j,y in enumerate([10,25,5,20]):
            x=42+j*9
            for dx in (-2,2):line(x+dx,y-11-dx*.24,x+dx,y+11-dx*.24,.95)
            for dy in (-4,4):line(x-4.2,y+dy+1.3,x+4.2,y+dy-1.3,2.5)
        if index==-1:
            for y in (1,21):
                shape([(79,y+12),(86,y),(90,y),(80.5,y+12),(92,y+12),(92,y+14),(79,y+14)])
                shape([(86,y+8),(90,y+4),(90,y+18),(86,y+18)])
        return drawing
    line(width-.55,0,width-.55,40,1.1)
    if index==8:
        line(width-2,0,width-2,40,4)
        line(width-8,0,width-8,40)
    points=[(13+slot*26,staff_y[pitch(fret)]) for slot,fret,*_ in bars[index]]
    for x,y in points:
        if y in (-10,50):line(x-9,y,x+9,y,1.35)
        oval(x,y,6.4,4.45,21)
    # Two quarters followed by four beamed eighths. The ending is one beat.
    for x,y in points[:2]:
        d=1 if y>=20 else -1
        line(x+d*5.55,y-d,x+d*5.55,y-d*34,1.25)
    if index==8:return drawing
    for first,second in [(2,3),(4,5)]:
        pair=points[first:second+1]
        down=min(y for x,y in pair)<10
        d=-1 if down else 1
        beam=(max(y for x,y in pair)+30 if down else min(y for x,y in pair)-30)
        for x,y in pair:
            line(x+d*5.55,y-d,x+d*5.55,beam,1.25)
        line(pair[0][0]+d*5.55-.6,beam,pair[1][0]+d*5.55+.6,beam,4.6)
    if index in (1,5):
        # The smaller head is a slide destination, not an extra attack.
        x,y=points[3]
        line(x+8,y+1,x+20,y+4,1.4)
        oval(x+26,y+5,4.6,3.3,21)
    return drawing

def score_pdf(c,txt,line,w,h,ink,gray,accent,rule):
    for row,y in enumerate([202,326,480,604]):
        if row in (0,2):
            txt(39,y-45,'FIRST PASS' if row==0 else 'SECOND PASS',9.5,'Bold',accent)
            line(116,y-48,w-39,y-48,rule,.65)
        parts=[-1 if not row else -2,2*row,2*row+1]+([8] if row==3 else [])
        scale=(w-78)/sum(art[i].width for i in parts)
        x=39
        for i in parts:
            c.saveState()
            c.translate(x,h-y-74*scale)
            c.scale(scale,scale)
            renderPDF.draw(art[i],c,0,0)
            c.restoreState()
            if i>=0:
                txt(x+4,y-23,'END' if i==8 else f'{i+1:02}',9,'Bold',accent)
                for step,fret,*_ in bars[i]:
                    txt(x+(13+26*step)*scale,y+76,'P' if fret[0] in 'GD' else 'T',9,'Bold',accent,'mid')
            x+=art[i].width*scale
    line(39,708,w-39,708,ink,1.15)
    txt(39,733,'T   Thumb slap                 P   Pop                 E major                 4/4 time',10,'Bold')
    txt(39,759,'Electric bass sounds one octave below the written notes. In bars 2 and 6, the small B marks',10.3)
    txt(39,775,'the end of the slide from C sharp. Pop the high B again on the last eighth note of the bar.',10.3)
    line(39,793,w-39,793,rule)
    txt(39,810,'Fluorescent Adolescent    /    Electric bass',9,'Text',gray)
    txt(w-39,810,'1 / 1',9,'Bold',gray,'right')
    c.showPage();c.save()

def combined_pdf(c,txt,line,w,h,ink,gray,accent,rule):
    for row in range(4):
        parts=[-1 if not row else -2,2*row,2*row+1]+([8] if row==3 else [])
        scale=(w-78)/sum(art[i].width for i in parts)
        x,y=39,163+row*154
        tab=y+72
        start=x+art[parts[0]].width*scale
        for j,s in enumerate('GDAE'):
            txt(start-11,tab+j*11+3,s,8,'Bold',gray,'mid')
            line(start,tab+j*11,w-39,tab+j*11,gray,.55)
        txt(39,y-18,'PASS 1' if row<2 else 'PASS 2',8,'Bold',gray)
        for i in parts:
            c.saveState()
            c.translate(x,h-y-74*scale)
            c.scale(scale,scale)
            renderPDF.draw(art[i],c,0,0)
            c.restoreState()
            if i>=0:
                txt(x+3,y-18,'END' if i==8 else f'{i+1:02}',9,'Bold',accent)
                line(x,tab,x,tab+33,ink,1)
                def digit(cx,cy,num):
                    c.setFillColor(HexColor('#ffffff'))
                    c.rect(cx-5,h-cy-5,10,10,fill=1,stroke=0)
                    txt(cx,cy+3.5,str(num),12,'Mono',ink,'mid')
                for step,fret,*_ in bars[i]:
                    cx=x+(13+26*step)*scale
                    digit(cx,tab+11*'GDAE'.index(fret[0]),fret[1:])
                    txt(cx,y+120,'P' if fret[0] in 'GD' else 'T',8,'Bold',accent,'mid')
                    if step==5 and fret=='G6':
                        digit(cx+26*scale,tab,4)
                        line(cx+6,tab-3,cx+26*scale-6,tab+3,accent,1)
            x+=art[i].width*scale
        line(x,tab,x,tab+33,ink,2 if row==3 else 1)
        if row==3:line(x-4,tab,x-4,tab+33,ink,1)
    line(39,762,w-39,762,rule)
    txt(39,782,'T   Thumb slap          P   Pop          0   Open string          \\   Slide down',10,'Bold')
    txt(39,804,'Electric bass sounds one octave below the written notes.',9,'Text',gray)
    txt(w-39,804,'1 / 1',9,'Bold',gray,'right')
    c.showPage();c.save()

def build_pdf(sheet=False, combined=False):
    for label,font in [('Text','segoeui'),('Bold','segoeuib'),('Strong','seguibl'),('Mono','consolab')]:
        pdfmetrics.registerFont(TTFont(label,'C:/Windows/Fonts/'+font+'.ttf'))
    w,h=A4
    c=Canvas(str(combined_path if combined else score_path if sheet else pdf_path),pagesize=A4, pageCompression=1)
    c.setTitle(title)
    c.setAuthor("Arctic Monkeys")
    c.setSubject("Original bass by Nick O’Malley. Transcribed from Jack’s video performance.")
    ink='#1B1D21'; gray='#59626A'; rule='#D4D7D7'; accent='#C74019'
    x0=39; x1=w-39; left=x0+25
    def txt(x,y,s,sz=10,f='Text',color=ink,align='left'):
        c.setFillColor(HexColor(color))
        c.setFont(f,sz)
        {'left':c.drawString,'mid':c.drawCentredString,'right':c.drawRightString}[align](x,h-y,s)
    def line(x,y,u,v,col=ink,weight=.7):
        c.setStrokeColor(HexColor(col));c.setLineWidth(weight)
        c.line(x,h-y,u,h-v)
    def white(x,y):
        c.setFillColor(HexColor('#ffffff'));c.rect(x-7,h-y-6,14,12,stroke=0,fill=1)
    def mark(x,y):
        c.setLineCap(1)
        for j,a in enumerate([3,6,10,5,8,3]):
            line(x+j*4,y+a,x+j*4,y-a,accent,2.7)
        c.setLineCap(0)
    mark(x0+2,42)
    txt(x0+34,45,'ARCTIC MONKEYS    /    '+('SHEET MUSIC + TAB' if combined else 'SHEET MUSIC' if sheet else 'BASS TAB'),10,'Bold',accent)
    txt(x1,45,'SLAP & POP',10,'Bold',gray,'right')
    txt(x0-1,84,title,min(22,(x1-x0)/pdfmetrics.stringWidth(title,'Strong',1)),'Strong')
    txt(x1,113,'4/4     •     ≈ 124 BPM',10.5,'Bold',ink,'right')
    txt(x0,113,'Standard tuning   E A D G',10.5,'Bold',gray)
    txt(w/2+12,113,'Video performance by Jack',10.5,'Text',gray,'mid')
    line(x0,129,x1,129,ink,1.3)
    if combined:
        return combined_pdf(c,txt,line,w,h,ink,gray,accent,rule)
    if sheet:
        return score_pdf(c,txt,line,w,h,ink,gray,accent,rule)
    for row,y in enumerate([193,319,471,597]):
        if row in [0,2]:
            txt(x0,y-38,'FIRST PASS' if row==0 else 'SECOND PASS',9.5,'Bold',accent)
            line(x0+77,y-41,x1,y-41,rule,.65)
        for i,s in enumerate('GDAE'):
            txt(x0+7,y+i*14+3.3,s,10,'Bold',gray,'mid')
            line(left,y+14*i,x1,y+i*14,'#666D72',.65)
        unit=(x1-left)/(18 if row==3 else 16)
        starts=[0,8,16] if row==3 else [0,8]
        for k,offset in enumerate(starts):
            index=row*2+k
            x=left+offset*unit
            last=index==8
            line(x,y,x,y+42,ink,.95)
            txt(x,y-13,'END' if last else f'{index+1:02}',9,'Bold',accent)
            for step in range(2 if last else 8):
                pos=x+(step+.5)*unit
                txt(pos,y+76,str(step//2+1) if step%2==0 else '&',9.5,'Bold' if step%2==0 else 'Text',gray,'mid')
                if step%2==0 and step>0:
                    c.setDash(1.25,2.5)
                    line(pos-unit*.5,y+2,pos-unit*.5,y+40,'#C5CACE',.55)
                    c.setDash()
            for step,fret,*_ in bars[index]:
                pos=x+(step+.5)*unit
                base=y+14*'GDAE'.index(fret[0])
                white(pos,base)
                txt(pos,base+4.1,fret[1:],14,'Mono',ink,'mid')
                txt(pos,y+61,'P' if fret[0] in 'DG' else 'T',8.7,'Bold',accent,'mid')
                if step==5 and fret=='G6':
                    white(pos+unit,base)
                    line(pos+6,base-4,pos+unit-6,base+4,accent,1.3)
                    txt(pos+unit,base+4.1,'4',14,'Mono',ink,'mid')
        line(x1,y,x1,y+42,ink,2.5 if row==3 else .95)
        if row==3:line(x1-4,y,x1-4,y+42,ink,.9)
    line(x0,708,x1,708,ink,1.15)
    for at,code,word in [(0,'0','Open string'),(121,'T','Thumb slap'),(249,'P','Pop'),(342,'\\','Slide down')]:
        txt(x0+at,733,code,12,'Mono',accent)
        txt(x0+15+at,733,word,10,'Bold')
    txt(x0,760,'Count eighth notes along the bottom of each line. In bars 2 and 6, slide from fret 6 to 4',10.4)
    txt(x0,776,'on the G string as you move to fret 2 on the A string. Pop the G string again on the “&” of 4.',10.4)
    line(x0,793,x1,793,rule)
    txt(x0,810,'Fluorescent Adolescent    /    Four-string bass',9,'Text',gray)
    txt(x1,810,'1 / 1',9,'Bold',gray,'right')
    c.showPage();c.save()

def extract_audio(movie):
    rate=24000
    # Preserve the first pluck and raise the take by 1 dB, reserving peak headroom.
    raw=subprocess.check_output([imageio_ffmpeg.get_ffmpeg_exe(),'-v','error','-i',movie,
        '-map','0:a:0','-ss',str((t0-10)/1000),'-t',str((times[-1]+481.5)/1000),'-vn',
        '-ac','1','-ar',str(rate),'-f','s16le','-'])
    samples=array.array('h',raw)
    gain=min(10**(1/20), 32000/max(1,max(map(abs,samples))))
    samples=array.array('h',(round(v*gain) for v in samples))
    buf=BytesIO()
    with wave.open(buf,'wb') as wav:
        wav.setparams((1,2,rate,0,'NONE','not compressed'))
        wav.writeframes(samples.tobytes())
    peaks=[]
    for i in range(200):
        part=samples[len(samples)*i//200:len(samples)*(i+1)//200]
        peaks.append(round((sum(v*v for v in part)/len(part))**.36))
    return buf.getvalue(),peaks

def build_page(movie):
    raw,peaks=extract_audio(movie)
    subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(),'-v','error','-y','-ss',str((t0-10)/1000),
        '-i',movie,'-t',str((times[-1]+481.5)/1000),'-map','0:v:0','-map','0:a:0',
        '-vf','crop=1200:400:150:436','-map_metadata','-1','-c:v','libx264','-crf','18',
        '-pix_fmt','yuv420p','-g','30','-c:a','aac','-b:a','192k','-movflags','+faststart',video_path],check=True)
    template = (src/'player.html.in').read_text('utf-8')
    template=template.replace('@VIDEO@',base64.b64encode(video_path.read_bytes()).decode())
    template=template.replace('@COMBINED@',base64.b64encode(combined_path.read_bytes()).decode())
    svgs={i:base64.b64encode(renderSVG.drawToString(image).encode()).decode() for i,image in art.items()}
    template=template.replace('@ART@',json.dumps(svgs)).replace('@STAFF_Y@',json.dumps(staff_y))
    for key,data in [('MID',mid_path.read_bytes()),('PDF',pdf_path.read_bytes()),('SCORE',score_path.read_bytes()),('WAV',raw)]:
        template=template.replace('@'+key+'@',base64.b64encode(data).decode())
    template=template.replace('@WAVEFORM@',json.dumps(peaks))
    (out/'index.html').write_text(template,encoding='utf-8')

if __name__=='__main__':
    art={i:engraving(i) for i in range(-2,9)}
    build_midi()
    build_pdf()
    build_pdf(True)
    build_pdf(combined=True)
    build_page(sys.argv[1] if len(sys.argv)>1 else Path.home()/'Desktop'/'jack-base.MOV')

