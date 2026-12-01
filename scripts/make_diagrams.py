"""Редактируемые схемы SVG/draw.io и BPMN 2.0; изображения для отчёта."""
from pathlib import Path
from xml.sax.saxutils import escape
from lxml import etree as E
import json,subprocess,textwrap,shutil,os
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.colors import HexColor

ROOT=Path(__file__).resolve().parents[1]; OUT=ROOT/'diagrams'; OUT.mkdir(exist_ok=True)
FONT='/System/Library/Fonts/Supplemental/Arial.ttf'
pdfmetrics.registerFont(TTFont('Diagram',FONT))
BIN=os.environ.get('PDFTOPPM') or shutil.which('pdftoppm')
if not BIN: raise RuntimeError('Установите Poppler или задайте PDFTOPPM')


def figure(name,title,boxes,edges,lanes=(),size=(1000,700),bpmn=False):
    w,h=size; parts=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">',
                    '<defs><marker id="arrow" markerWidth="10" markerHeight="8" refX="9" refY="4" orient="auto"><path d="M0 0 L10 4 L0 8" fill="none" stroke="#222"/></marker></defs>',
                    '<rect width="100%" height="100%" fill="white"/>']
    c=canvas.Canvas(str(OUT/(name+'.pdf')),pagesize=(w,h)); c.setTitle(title)
    def line(x1,y1,x2,y2): c.line(x1,h-y1,x2,h-y2)
    def text(x,y,s,size=18):
        parts.append(f'<text x="{x}" y="{y}" font-family="Arial" font-size="{size}" fill="#111">{escape(s)}</text>')
        c.setFont('Diagram',size); c.drawString(x,h-y,s)
    text(25,34,title,23)
    for label,y0,lh in lanes:
        parts.append(f'<rect x="20" y="{y0}" width="960" height="{lh}" fill="#fafafa" stroke="#555"/>')
        c.setFillColor(HexColor('#fafafa'));c.rect(20,h-y0-lh,960,lh,fill=1);c.setFillColor(HexColor('#111'))
        text(32,y0+27,label,17)
    byid={b[0]:b for b in boxes}
    for ident,label,x,y,bw,bh,shape in boxes:
        c.setStrokeColor(HexColor('#222')); c.setLineWidth(1.5)
        if shape in ('start','end'):
            parts.append(f'<circle cx="{x+bw/2}" cy="{y+bh/2}" r="{bw/2}" fill="white" stroke="#222" stroke-width="{3 if shape=="end" else 1.5}"/>')
            c.setFillColor(HexColor('#ffffff'));c.circle(x+bw/2,h-y-bh/2,bw/2,stroke=1,fill=1)
            if shape=='end': c.circle(x+bw/2,h-y-bh/2,bw/2-3,stroke=1,fill=0)
        elif shape=='gateway':
            points=f'{x+bw/2},{y} {x+bw},{y+bh/2} {x+bw/2},{y+bh} {x},{y+bh/2}'
            parts.append(f'<polygon points="{points}" fill="white" stroke="#222"/>')
            p=c.beginPath();p.moveTo(x+bw/2,h-y);p.lineTo(x+bw,h-y-bh/2);p.lineTo(x+bw/2,h-y-bh);p.lineTo(x,h-y-bh/2);p.close();c.drawPath(p,fill=0,stroke=1)
        else:
            fill='#eef3f8' if shape=='service' else '#ffffff'
            parts.append(f'<rect x="{x}" y="{y}" width="{bw}" height="{bh}" rx="{10 if bpmn else 1}" fill="{fill}" stroke="#222"/>')
            c.setFillColor(HexColor(fill));c.roundRect(x,h-y-bh,bw,bh,10 if bpmn else 1,fill=1,stroke=1)
        c.setFillColor(HexColor('#111'))
        if label and shape=='gateway':
            text(x+bw/2-6,y+bh/2+6,'×',22)
            for k,s in enumerate(label.split('\n')): text(x-105 if name=='bpmn_as_is' else x-5,y+bh+25+k*20,s,16)
        elif label:
            lines=[]
            for segment in label.split('\n'): lines.extend(textwrap.wrap(segment,width=max(9,int(bw/10))) or [''])
            fs=17 if shape=='gateway' else 18
            for k,s in enumerate(lines): text(x+10,y+25+k*23,s,fs)
    for idx,(src,dst,label,points) in enumerate(edges):
        pts=' '.join(f'{x},{y}' for x,y in points)
        parts.append(f'<polyline points="{pts}" fill="none" stroke="#222" stroke-width="1.5" marker-end="url(#arrow)"/>')
        c.setStrokeColor(HexColor('#222'))
        for (x1,y1),(x2,y2) in zip(points,points[1:]):line(x1,y1,x2,y2)
        (x1,y1),(x2,y2)=points[-2:]; import math
        a=math.atan2(y2-y1,x2-x1)
        for d in (-.45,.45):line(x2,y2,x2-10*math.cos(a+d),y2-10*math.sin(a+d))
        if label:
            p1,p2=points[0],points[1]
            mid=((p1[0]+p2[0])/2,(p1[1]+p2[1])/2)
            lines=label.split('\n')
            for k,part in enumerate(lines):
                tw=pdfmetrics.stringWidth(part,'Diagram',15)
                tx=mid[0]+10 if p1[0]==p2[0] else mid[0]-tw/2
                text(tx,mid[1]-8-(len(lines)-1-k)*18,part,15)
    parts.append('</svg>'); (OUT/(name+'.svg')).write_text('\n'.join(parts))
    c.save()
    subprocess.run([BIN,'-png','-singlefile','-scale-to','1800',str(OUT/(name+'.pdf')),str(OUT/name)],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    # diagrams.net: все фигуры и линии остаются редактируемыми объектами.
    mx=E.Element('mxfile',host='app.diagrams.net');dia=E.SubElement(mx,'diagram',name=title)
    model=E.SubElement(dia,'mxGraphModel'); root=E.SubElement(model,'root')
    E.SubElement(root,'mxCell',id='0');E.SubElement(root,'mxCell',id='1',parent='0')
    for ident,label,x,y,bw,bh,shape in boxes:
        style='whiteSpace=wrap;html=0;fontSize=18;fillColor=#ffffff;'
        style+= 'ellipse;' if shape in ('start','end') else 'rhombus;' if shape=='gateway' else 'rounded=1;'
        cell=E.SubElement(root,'mxCell',id=ident,value=label,style=style,vertex='1',parent='1')
        E.SubElement(cell,'mxGeometry',x=str(x),y=str(y),width=str(bw),height=str(bh),attrib={'as':'geometry'})
    for i,(src,dst,label,points) in enumerate(edges):
        cell=E.SubElement(root,'mxCell',id=f'e{i}',value=label,style='endArrow=block;html=0;fontSize=16;',edge='1',parent='1',source=src,target=dst)
        geo=E.SubElement(cell,'mxGeometry',relative='1',attrib={'as':'geometry'})
        arr=E.SubElement(geo,'Array',attrib={'as':'points'})
        for x,y in points[1:-1]:E.SubElement(arr,'mxPoint',x=str(x),y=str(y))
    E.ElementTree(mx).write(str(OUT/(name+'.drawio')),encoding='utf-8',xml_declaration=True)
    if bpmn:
        ns={'bpmn':'http://www.omg.org/spec/BPMN/20100524/MODEL','bpmndi':'http://www.omg.org/spec/BPMN/20100524/DI','dc':'http://www.omg.org/spec/DD/20100524/DC','di':'http://www.omg.org/spec/DD/20100524/DI'}
        q=lambda p,t:'{'+ns[p]+'}'+t
        defs=E.Element(q('bpmn','definitions'),nsmap=ns,id='Definitions_'+name,targetNamespace='https://practice23.local/bpmn')
        proc=E.SubElement(defs,q('bpmn','process'),id='Process_'+name,isExecutable='false')
        for ident,label,x,y,bw,bh,shape in boxes:
            tag={'start':'startEvent','end':'endEvent','gateway':'exclusiveGateway','service':'serviceTask'}.get(shape,'userTask')
            elem=E.SubElement(proc,q('bpmn',tag),id=ident,name=label)
            for i,(src,dst,_,_) in enumerate(edges):
                if dst==ident:E.SubElement(elem,q('bpmn','incoming')).text=f'Flow_{i}'
                if src==ident:E.SubElement(elem,q('bpmn','outgoing')).text=f'Flow_{i}'
        for i,(src,dst,label,_) in enumerate(edges):E.SubElement(proc,q('bpmn','sequenceFlow'),id=f'Flow_{i}',sourceRef=src,targetRef=dst,name=label)
        if lanes:
            ls=E.SubElement(proc,q('bpmn','laneSet'),id='LaneSet')
            for k,(label,y0,lh) in enumerate(lanes):
                lane=E.SubElement(ls,q('bpmn','lane'),id=f'Lane_{k}',name=label)
                for ident,_,x,y,bw,bh,_ in boxes:
                    if y0<=y+bh/2<y0+lh:E.SubElement(lane,q('bpmn','flowNodeRef')).text=ident
        diagram=E.SubElement(defs,q('bpmndi','BPMNDiagram'),id='Diagram_'+name)
        plane=E.SubElement(diagram,q('bpmndi','BPMNPlane'),id='Plane_'+name,bpmnElement='Process_'+name)
        for ident,_,x,y,bw,bh,_ in boxes:
            shape=E.SubElement(plane,q('bpmndi','BPMNShape'),id='Shape_'+ident,bpmnElement=ident)
            E.SubElement(shape,q('dc','Bounds'),x=str(x),y=str(y),width=str(bw),height=str(bh))
        for k,(_,y0,lh) in enumerate(lanes):
            shape=E.SubElement(plane,q('bpmndi','BPMNShape'),id=f'Shape_Lane_{k}',bpmnElement=f'Lane_{k}',isHorizontal='true')
            E.SubElement(shape,q('dc','Bounds'),x='20',y=str(y0),width='960',height=str(lh))
        for i,(_,_,_,points) in enumerate(edges):
            edge=E.SubElement(plane,q('bpmndi','BPMNEdge'),id=f'Edge_{i}',bpmnElement=f'Flow_{i}')
            for x,y in points:E.SubElement(edge,q('di','waypoint'),x=str(x),y=str(y))
        E.ElementTree(defs).write(str(OUT/(name+'.bpmn')),encoding='utf-8',xml_declaration=True)


boxes=[('start','',60,160,40,40,'start'),('request','Зарегистрировать заявку',140,130,170,100,'user'),
       ('check','Собрать сведения о ресурсах',370,130,180,100,'user'),('gate','Данные полны?',610,140,100,100,'gateway'),
       ('plan','Вручную подобрать узел и время',770,130,180,100,'user'),('clarify','Уточнить сведения',570,390,180,95,'user'),
       ('approve','Проверить и утвердить план',770,390,180,95,'user'),('archive','Сохранить согласованный план',330,530,200,95,'user'),('end','',210,555,40,40,'end')]
edges=[('start','request','',[(100,180),(140,180)]),('request','check','',[(310,180),(370,180)]),
       ('check','gate','',[(550,180),(610,190)]),('gate','plan','Да',[(710,190),(770,180)]),
       ('gate','clarify','Нет',[(660,240),(660,390)]),('clarify','check','Повтор',[(570,435),(500,435),(500,230)]),
       ('plan','approve','',[(860,230),(860,390)]),('approve','archive','',[(860,485),(860,575),(530,575)]),
       ('archive','end','',[(330,575),(250,575)])]
figure('bpmn_as_is','BPMN AS-IS: ручное планирование',boxes,edges,[('Специалист планирования',70,240),('Ответственный за ресурсы',310,350)],bpmn=True)

boxes2=[('start','',60,150,40,40,'start'),('input','Подготовить заявки и реестр узлов',150,120,190,95,'user'),
        ('review','Проверить рекомендацию',400,120,190,95,'user'),('agree','Утвердить?',650,120,100,100,'gateway'),
        ('approved','Сохранить решение оператора',790,120,180,95,'user'),('end','',860,260,40,40,'end'),
        ('validate','Проверить формат и ограничения',150,400,190,95,'service'),('valid','Данные корректны?',390,400,100,100,'gateway'),
        ('schedule','Составить план и расчёт энергии',560,400,190,95,'service'),('store','Сохранить предложение в БД',790,400,180,95,'service')]
edges2=[('start','input','',[(100,170),(150,170)]),('input','validate','',[(245,215),(245,400)]),
        ('validate','valid','',[(340,450),(390,450)]),('valid','schedule','Да',[(490,450),(560,450)]),
        ('valid','input','Нет',[(440,400),(440,330),(180,330),(180,215)]),('schedule','store','',[(750,450),(790,450)]),
        ('store','review','',[(880,400),(880,350),(495,350),(495,215)]),('review','agree','',[(590,170),(650,170)]),
        ('agree','approved','Да',[(750,170),(790,170)]),('agree','input','Доработка',[(700,120),(700,105),(245,105),(245,120)]),
        ('approved','end','',[(880,215),(880,260)])]
figure('bpmn_to_be','BPMN TO-BE: подготовка и утверждение рекомендации',boxes2,edges2,[('Специалист планирования (организационные действия)',60,270),('Программный компонент (реализовано)',330,290)],bpmn=True)

figure('er','Логическая модель данных',[
 ('run','planning_run\nPK id\ncreated_at, horizon\nsource, result',360,60,270,150,'box'),
 ('node','node\nPK run_id, id\nFK run_id\ncpu, ram_gb, disk_gb\nidle_w, peak_w',35,290,280,190,'box'),
 ('job','job\nPK run_id, id\nFK run_id\nресурсы, сроки\npriority, duration',680,290,280,190,'box'),
 ('rec','recommendation\nPK run_id, job_id\nFK run_id, job_id\nFK run_id, node_id\nstatus, start, end, reason',345,400,310,210,'box'),
 ('device','auxiliary_device\nPK run_id, id\nFK run_id\ncount, power_w, hours',35,65,280,150,'box')],
 [('run','node','1 : N',[(410,210),(410,255),(175,255),(175,290)]),('run','job','1 : N',[(585,210),(585,255),(820,255),(820,290)]),
  ('run','device','1 : N',[(360,140),(315,140)]),('node','rec','1 : 0..N',[(175,480),(175,550),(345,550)]),
  ('job','rec','1 : 1',[(820,480),(820,650),(500,650),(500,610)])])

figure('dfd','Схема информационных потоков (DFD уровня 0)',[
 ('operator','Специалист\nЗаявки и реестр',30,100,260,100,'box'),
 ('calc','0. Планировщик ресурсов\nПроверка → размещение\n→ расчёт энергии',370,260,300,150,'service'),
 ('db','D1 PostgreSQL\nВходные данные\nВерсии рекомендаций',350,510,330,120,'box'),
 ('result','Специалист\nРекомендации и причины\nРешение об утверждении',790,270,190,140,'box'),
 ('devices','Учебные характеристики\nмощности устройств',30,470,260,110,'box')],
 [('operator','calc','JSON: заявки, узлы',[(290,150),(520,150),(520,260)]),
 ('devices','calc','Характеристики',[(160,470),(160,350),(370,350)]),
 ('calc','db','Сохранение версии',[(520,410),(520,510)]),('calc','result','План,\nэнергия,\nпричины',[(670,330),(790,330)])])

figure('components','Компоненты программной системы',[
 ('input','JSON\nЗаявки, узлы, устройства',25,80,270,100,'box'),('core','core.py\nВалидация, планирование\nи расчёт энергии',365,80,280,130,'service'),
 ('cli','CLI / HTTP\nПлан, /health, /metrics',730,80,245,130,'box'),('storage','storage.py\nТранзакционная запись',365,310,280,100,'box'),
 ('pg','PostgreSQL\nВерсии планов\nРезервная копия',365,520,280,130,'box'),('deploy','Docker Compose\n2 API + Nginx\nAnsible: конфигурация',35,320,270,140,'box'),
 ('monitor','Контроль состояния\nМетрики и журналы\nPrometheus: проект',730,330,245,140,'box')],
 [('input','core','',[(295,130),(365,130)]),('core','cli','',[(645,130),(730,130)]),('core','storage','',[(505,210),(505,310)]),
  ('storage','pg','',[(505,410),(505,520)]),('deploy','core','Запуск',[(170,320),(170,250),(420,250),(420,210)]),
  ('cli','monitor','Проверки',[(850,210),(850,330)])])

result=json.loads((ROOT/'results/plan.json').read_text())
boxes=[];edges=[]
for i,row in enumerate(result['recommendations']):
 label=f"{row['job_id']}\n{row['node_id'] or 'не размещена'}\n{row['start']}–{row['end']} мин" if row['node_id'] else f"{row['job_id']}\nРесурсов недостаточно"
 boxes.append((f'j{i}',label,40+i*190,170,175,160,'box'))
figure('control_plan','Контрольный результат: 4 назначения, 1 отказ',boxes,edges,size=(1000,420))
print('Created SVG, draw.io, BPMN, PDF and PNG sources for six figures')
