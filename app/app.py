from pathlib import Path
from datetime import datetime
import base64, hashlib, json, uuid, re
from html import escape as e
from urllib.parse import urlsplit
import streamlit as st
import pandas as pd
from PIL import Image
from engine import load_model, decode, predict, decide
from report import pdf

st.set_page_config(page_title="LeafCare | Plant health",page_icon="🌿",layout="wide")
here=Path(__file__).resolve().parent
root=here.parent
path=root/'artifacts/leafcare.pt'
data=(root/'knowledge/care.json').read_bytes()
care=json.loads(data)
kb=hashlib.sha256(data).hexdigest()[:8]
state=st.session_state
state.setdefault('serial',0)
icons={
 'leaf':'M20 3C18 7 4 2 4 13a7 7 0 0 0 12 5c5-4 4-12 4-15ZM3 21l12-11',
 'sun':'M12 1v3m0 16v3M1 12h3m16 0h3M4 4l2 2m12 12 2 2M4 20l2-2M18 6l2-2M17 12a5 5 0 1 1-10 0 5 5 0 1 1 10 0',
 'focus':'M3 9V4h5m8 0h5v5m0 6v5h-5m-8 0H3v-5M16 12a4 4 0 1 1-8 0 4 4 0 1 1 8 0',
 'camera':'M3 7h4l2-3h6l2 3h4v13H3ZM16 13a4 4 0 1 1-8 0 4 4 0 1 1 8 0',
 'tips':'M9 18c0-4-4-4-4-9a7 7 0 0 1 14 0c0 5-4 5-4 9ZM10 21h4'}
def icon(k):
    stroke = "#e5ffbc" if k=="logo" else "#236548"
    if k=="logo": k="leaf"
    svg=f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="{stroke}" stroke-linecap="round" stroke-linejoin="round" stroke-width="1.8"><path d="{icons[k]}"/></svg>'
    return '<img alt="" src="data:image/svg+xml;base64,'+base64.b64encode(svg.encode()).decode()+'">'
def heading(text,key='leaf'):
    st.html(f'<div class="paneltitle">{icon(key)}{e(text)}</div>')
@st.cache_data
def background(stamp):
    return base64.b64encode((here/'leaf.png').read_bytes()).decode()
st.html('<style>'+(here/'style.css').read_text()+'</style>')
def banner(label,title,subtitle):
    img=background((here/'leaf.png').stat().st_mtime_ns)
    st.html(f'''<section class="hero" style="background-image:linear-gradient(90deg,#e5f2df 0%,#e5f2dfaa 40%,transparent 69%),url(data:image/png;base64,{img})">
      <div class="eyebrow">{label}</div><h1>{title}</h1><p>{subtitle}</p></section>''')
def display_name(label):
    c=care.get(label)
    return (c['crop']+' · '+c['condition']) if c else label.replace('___',' · ').replace('_',' ')
def sections(entry):
    if not entry: return []
    return [('What to look for',entry['signs']),('What to do today',entry['today']),
            ('Prevention & monitoring',entry['prevention']),
            ('When to get help','If symptoms spread, the crop is declining or you are unsure of the cause, contact a local plant clinic. Send photos before moving plant material.')]
def record(status,message,entry,crop,version,scores=None,reference=False):
    now=datetime.now().astimezone()
    source=entry.get('source','')
    title=entry.get('condition',status)
    if reference and entry['category']=='Healthy': title='Routine monitoring'
    return dict(title=title,status=status,crop=crop,date=now.strftime('%d %b %Y  %H:%M %z'),
                id='LC-'+uuid.uuid4().hex[:8].upper(),message=message,sections=sections(entry),
                scores=scores or [],source=source,publisher=urlsplit(source).hostname or '',
                version=version+'  /  Care library '+kb,reference=reference)
def download(r,include=False):
    slug=re.sub('[^a-zA-Z0-9]+','_',r['crop']+'_'+r['title']).strip('_')
    st.download_button('Download care sheet (PDF)' if r['reference'] else 'Download report (PDF)',
        pdf(r,include),f"LeafCare_{slug}_{r['id']}.pdf",'application/pdf',type='primary',
        width='stretch',on_click='ignore',icon=':material/download:')
def advice(r):
    for title,body in r['sections']:
        st.html(f'<div class="block"><b>{e(title)}</b><p>{e(body)}</p></div>')
    if r['source']:
        st.link_button('Source · '+r['publisher'],r['source'],icon=':material/open_in_new:')
def guide():
    heading('Photo tips','tips')
    for key,title,body in [('leaf','Use a single leaf','Place one leaf against a plain background.'),
                           ('sun','Find soft daylight','Avoid flash, glare and heavy shadows.'),
                           ('focus','Keep the edges sharp','Include the whole leaf and focus on the affected area.')]:
        st.html(f'<div class="tip">{icon(key)}<div><b>{title}</b><p>{body}</p></div></div>')
    st.html('<div class="safe"><b>Private by default</b><br>When running on your Mac, photos stay on your device. LeafCare does not save uploads to disk.</div>')
def reset():
    state.serial+=1
    state.pop('result',None)
def scan():
    banner('PLANT HEALTH CHECK','Scan a leaf','Check for visible signs of disease and get practical care advice for your plant.')
    model=None
    if path.exists():
        try:
            stamp=path.stat()
            model,labels,version=load_model(path,(stamp.st_size,stamp.st_mtime_ns))
        except Exception as exc:
            st.warning('Cannot load this checkpoint. Export a full LeafCare model from notebook 02. '+str(exc)[:140])
    else:
        st.info('To enable scanning, run the export cell in notebook 02 and save artifacts/leafcare.pt. You can browse the care library now.')
    active=labels if model is not None else list(care)
    crops=sorted({care[k]['crop'] for k in active if k in care})
    left,right=st.columns([1.4,1],gap='medium')
    key=str(state.serial)
    with left,st.container(key='scanpanel'):
        heading('Leaf photo','camera')
        source=st.segmented_control('Photo source',['Upload','Camera'],default='Upload',
            format_func=lambda s: ':material/upload: Upload' if s=='Upload' else ':material/photo_camera: Camera',
            label_visibility='collapsed',key='source'+key)
        f=None
        if source=='Upload':
            f=st.file_uploader('Upload a leaf photo',type=['png','jpg','jpeg','webp'],key='upload'+key,label_visibility='collapsed')
        elif source=='Camera':
            f=st.camera_input('Take a leaf photo',key='camera'+key)
        choice=st.selectbox('Crop (optional)',['Not sure']+crops+['Other crop'],key='choice'+key)
        if choice=='Other crop':
            st.warning('This crop is outside the model’s supported list. Check the library or consult a plant clinic.')
        elif choice in crops:
            entries=[care[k] for k in active if k in care and care[k]['crop']==choice]
            kinds={v['category']=='Healthy' for v in entries}
            if len(kinds)==1:
                st.warning('Coverage is limited to '+('healthy examples.' if True in kinds else 'affected examples. A healthy leaf can be misclassified.'))
        raw=f.getvalue() if f is not None else b''
        token=(source,hashlib.sha256(raw).hexdigest(),choice,version if model is not None else '',kb)
        if state.get('token')!=token:
            state.pop('result',None)
            state.token=token
        image=None
        if f is not None:
            try:
                image,issue=decode(raw)
                if issue: st.warning(issue)
                if 'result' not in state:
                    thumb=image.copy()
                    thumb.thumbnail((450,275))
                    st.image(thumb)
            except (ValueError,OSError,Image.DecompressionBombError, SyntaxError) as exc:
                st.error(str(exc) if isinstance(exc,ValueError) else 'Cannot read this image. Choose another photo.')
        if st.button('Analyze leaf',type='primary',icon=':material/center_focus_strong:',width='stretch',
                     disabled=image is None or model is None or choice=='Other crop'):
            with st.spinner('Checking your leaf…'):
                ranking,cam=[],None
                if not issue:
                    scores,cam=predict(model,image)
                    ranking=[(labels[i],float(scores[i])) for i in scores.argsort(descending=True)[:3]]
                status,msg,entry=decide(ranking,choice,care,issue)
                crop=entry.get('crop',choice)
                if entry:
                    cats={care[k]['category']=='Healthy' for k in labels if k in care and care[k]['crop']==crop}
                    if len(cats)==1: msg+=' Limited coverage for this crop. The model has '+('only healthy examples.' if True in cats else 'no healthy examples.')
                r=record(status,msg,entry,crop,version,[(display_name(k),s) for k,s in ranking] if entry else [])
                pic=image.copy()
                pic.thumbnail((700,700))
                r.update(photo=pic,cam=cam if entry else None)
                state.result=r
                st.rerun()
        if f is not None or choice!='Not sure':
            st.button('Reset scan',on_click=reset,icon=':material/refresh:',width='stretch')
    r=state.get('result')
    with right,st.container(key='guide'):
        if not r: guide()
        else:
            warn='' if r['scores'] else ' warn'
            st.html(f"""<span class="tag{warn}">{e(r['status'])}</span><div class="headline">{e(r['title'])}</div>""")
            st.write(r['message'])
            for label,s in r['scores']:
                st.html(f'<div class="score"><span>{e(label)}</span><b>{s:.1%}</b></div><div class="rail"><div style="width:{s*100}%"></div></div>')
            if r['scores']: st.caption('Model scores are uncalibrated. High scores can still be wrong.')
            include=st.checkbox('Include images in PDF',key='photos'+r['id'])
            download(r,include)
    if r:
        with st.container(key='details'):
            a,b=st.columns([1,1.25],gap='large')
            with a:
                heading('Photo review','focus')
                st.image(r['photo'],width=270)
                if r['cam'] is not None:
                    st.image(r['cam'],width=270,caption='Grad-CAM · Brighter areas influenced this prediction. They do not measure disease severity.')
            with b:
                if r['sections']:
                    heading('Care guidance')
                    advice(r)
                else: guide()
    with st.expander('Supported crops and conditions'):
        st.caption('One visible condition per image. Mixed infections and unsupported plants may be misclassified.')
        st.write(' · '.join(display_name(k) for k in active))
        missing=[k for k in active if k not in care]
        if missing: st.warning('No matching guidance for '+', '.join(missing))

def library():
    crops=sorted({v['crop'] for v in care.values()})
    banner('FIELD GUIDE','Care library',f'Explore {len(care)} entries across {len(crops)} crops. Search by condition, crop or visible signs.')
    with st.container(key='library'):
        a,b=st.columns([1,2])
        crop=a.selectbox('Filter by crop',['All crops']+crops)
        q=b.text_input('Search the guide',placeholder='Try yellow spots, mites or tomato').lower().strip()
        keys=[k for k,c in care.items() if crop in ['All crops',c['crop']] and q in (display_name(k)+' '+c['signs']+' '+c['category']).lower()]
        if not keys:
            st.info('No matches. Try a shorter search or select All crops.')
            return
        key=st.selectbox(f'Choose an entry ({len(keys)})',keys,format_func=display_name)
        c=care[key]
        r=record('Reference only', 'General crop guidance. No photograph was analyzed.',c,c['crop'],'PlantVillage guide',reference=True)
        if c['category']=='Healthy':
            r['sections']=r['sections'][1:]
        st.html(f'<span class="tag">{e(c["category"])}</span><div class="headline">{e(display_name(key))}</div>')
        advice(r)
        download(r)
def performance():
    banner('MODEL EVALUATION','Performance','Review test results and training progress from your local notebook.')
    folder=root/'artifacts/full'
    with st.container(key='perf'):
        if not (folder/'metrics.csv').is_file():
            st.info('Run the evaluation cell in notebook 02 to create artifacts/full/metrics.csv.')
            return
        try:
            table=pd.read_csv(folder/'metrics.csv',index_col=0)
            names=[s for s in table.index if s not in ('accuracy','macro avg','weighted avg')]
            a,b,c=st.columns(3)
            a.metric('Test accuracy',f"{table.loc['accuracy','precision']:.1%}")
            b.metric('Macro F1',f"{table.loc['macro avg','f1-score']:.3f}")
            c.metric('Test images',f"{int(table.loc['macro avg','support']):,}")
            st.caption('From artifacts/full/metrics.csv. Verify these files belong to your current model. Test-set results may differ from field performance.')
            tabs=st.tabs(['Training history','Class metrics','Confusion matrix'])
            with tabs[0]:
                if (folder/'efficientnet.csv').is_file():
                    history=pd.read_csv(folder/'efficientnet.csv')
                    if 'epoch' in history: history=history.set_index('epoch')
                    else: history.index+=1
                    for col in ['accuracy','loss','f1']:
                        st.write('**'+col.title()+' by epoch**')
                        st.line_chart(history[[col,'val_'+col]].rename(columns={col:'Training','val_'+col:'Validation'}),color=['#137451','#c58937'])
                else: st.info('Save efficientnet.csv from the training notebook to see curves.')
            with tabs[1]:
                st.dataframe(table.loc[names].rename(index=display_name).round(3),width='stretch')
                st.download_button('Download metrics', (folder/'metrics.csv').read_bytes(),'metrics.csv','text/csv')
            with tabs[2]:
                if (folder/'confusion.png').exists(): st.image(str(folder/'confusion.png'),caption='Rows are true classes. Columns are predicted classes.')
                else: st.info('Run the confusion matrix cell in notebook 02.')
        except (KeyError, ValueError,OSError) as exc: st.warning('Check the notebook evaluation files. '+str(exc))

a,b=st.columns([1,1.2],vertical_alignment='center')
a.html(f'<div class="brand">{icon("logo")}LeafCare</div>')
with b:
    view=st.pills('Navigation',['Scan','Care library','Performance'],default='Scan',key='nav',label_visibility='collapsed')
if view!='Scan' and view is not None: state.pop('result',None)
if view=='Care library': library()
elif view=='Performance': performance()
else: scan()
st.caption('LeafCare   /   Educational screening only. Confirm findings with a local agricultural adviser before treatment.')
