from pathlib import Path
from datetime import datetime
import json,torch,streamlit as st
from torch import nn
from torchvision import transforms as T, models
from PIL import Image,ImageOps
from report import pdf
root=Path(__file__).resolve().parents[1]
st.title("LeafCare")
st.caption("Single-leaf screening demo. Unsupported plants can still receive high scores.")
path=root/'artifacts/leafcare.pt'
if not path.exists():
    st.info("Copy full/leafcare.pt into artifacts/ and reload.")
    st.stop()
def make(name,labels,pretrained=False):
    if name=='cnn':
        return nn.Sequential(nn.Conv2d(3,16,3,2,1),nn.ReLU(),nn.MaxPool2d(2),
            nn.Conv2d(16,32,3,2,1),nn.ReLU(),nn.MaxPool2d(2),
            nn.Conv2d(32,64,3,2,1),nn.ReLU(),nn.AdaptiveAvgPool2d(1),nn.Flatten(),nn.Linear(64,len(labels)))
    m=models.efficientnet_b0(weights=models.EfficientNet_B0_Weights.DEFAULT if pretrained else None)
    m.classifier[1]=nn.Linear(m.classifier[1].in_features,len(labels))
    return m
@st.cache_resource
def load(stamp):
    b=torch.load(path,map_location='cpu',weights_only=True)
    if b['smoke']: raise ValueError('Use a full training export.')
    m=make(b['name'],b['labels'])
    m.load_state_dict(b['state'])
    return m.eval(),b['labels']
m,labels=load(path.stat().st_mtime_ns)
care=json.loads((root/'knowledge/care.json').read_text())
def healthy(label): return label.lower().endswith('healthy')
missing=[s for s in labels if not healthy(s) and s not in care]
with st.expander('Coverage and remaining care entries'):
    st.write('Labels',labels)
    st.write('Missing guidance',missing)
source=st.radio('Image source',['Upload','Camera'],horizontal=True)
f=st.file_uploader('Choose one leaf',type=['jpeg','jpg','png','webp']) if source=='Upload' else st.camera_input('Take a photo')
if f is None: st.stop()
try:
    if f.size>10_000_000: raise ValueError()
    with Image.open(f) as im:
        if im.width*im.height>20000000 or im.format not in ('JPEG','PNG','WEBP'): raise ValueError()
        img=ImageOps.exif_transpose(im).convert('RGB')
except (OSError,ValueError,Image.DecompressionBombError):
    st.error('Choose a valid image under 10 MB and 20 megapixels.')
    st.stop()
st.image(img,width=300)
if st.button('Analyze leaf'):
    tf=T.Compose([T.ToTensor(),T.Normalize([.485,.456,.406],[.229,.224,.225])])
    with torch.inference_mode():
        scores,ids=m(tf(ImageOps.pad(img,(224,224))).unsqueeze(0))[0].softmax(0).topk(min(3,len(labels)))
    label=labels[ids[0].item()]
    lines=[datetime.now().astimezone().isoformat(timespec='minutes'),'Educational screening only. Confirm with a local agricultural expert before taking action.']
    if scores[0]<.8 or scores[0]-scores[1]<.2:
        lines+=['Uncertain. Retake a clear photo in even light. No treatment suggested.']
    else:
        lines+=['Possible match: '+label,'Model scores (uncalibrated)']
        lines+=[f'{labels[i]}  {s:.1%}' for i,s in zip(ids.tolist(),scores.tolist())]
        if healthy(label): lines+=['No supported disease detected in this photo. Monitor for changes.']
        elif label in care:
            entry=care[label]
            lines+=['Today: '+entry['today'],'Prevention: '+entry['prevention'],'Source: '+entry['source']]
        else: lines+=['No verified care entry available. Seek local advice.']
    for line in lines: st.write(line)
    st.download_button('Download care report (PDF)',pdf(lines),'LeafCare.pdf','application/pdf',on_click='ignore')
