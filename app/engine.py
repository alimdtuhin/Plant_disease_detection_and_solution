import json,torch,streamlit as st
from torch import nn
from torchvision import transforms as T, models
from PIL import Image,ImageOps
def make(name,labels,pretrained=False):
    if name=='cnn':
        return nn.Sequential(nn.Conv2d(3,16,3,2,1),nn.ReLU(),nn.MaxPool2d(2),
            nn.Conv2d(16,32,3,2,1),nn.ReLU(),nn.MaxPool2d(2),
            nn.Conv2d(32,64,3,2,1),nn.ReLU(),nn.AdaptiveAvgPool2d(1),nn.Flatten(),nn.Linear(64,len(labels)))
    m=models.efficientnet_b0(weights=models.EfficientNet_B0_Weights.DEFAULT if pretrained else None)
    m.classifier[1]=nn.Linear(m.classifier[1].in_features,len(labels))
    return m

from io import BytesIO
import hashlib
from PIL import ImageFilter, ImageStat
import numpy as np

@st.cache_resource(max_entries=1)
def load_model(path, stamp):
    bundle = torch.load(path, map_location="cpu", weights_only=True)
    labels = bundle["labels"]
    name = bundle["name"]
    if bundle.get("smoke") or name not in ("efficientnet", "cnn"):
        raise ValueError("Expected a full LeafCare checkpoint.")
    if not isinstance(labels,list) or len(set(labels)) != len(labels) or len(labels)<2:
        raise ValueError("Invalid class list.")
    model = make(name, labels)
    model.load_state_dict(bundle["state"])
    version = ("EfficientNet-B0" if name=="efficientnet" else "CNN")
    version += " / " + hashlib.sha256(path.read_bytes()).hexdigest()[:10]
    return model.eval().requires_grad_(False), labels, version

def decode(data):
    if len(data)>10_000_000:
        raise ValueError("Choose a file smaller than 10 MB.")
    with Image.open(BytesIO(data)) as im:
        if im.format not in ("PNG","JPEG","WEBP") or im.width*im.height>20_000_000:
            raise ValueError("Use JPEG, PNG or WebP up to 20 megapixels.")
        image = ImageOps.exif_transpose(im).convert("RGB")
    image.info.clear()
    gray = ImageOps.pad(image.convert("L"), (256,256)).crop((20,20,236,236))
    brightness = ImageStat.Stat(gray).mean[0]
    edges = ImageStat.Stat(gray.filter(ImageFilter.FIND_EDGES).crop((2,2,214,214))).stddev[0]
    if min(image.size)<100:
        return image, "Move closer and use a higher-resolution photo."
    if brightness<32 or brightness>239:
        return image, "Try soft daylight without glare or heavy shadows."
    if edges<6:
        return image, "There is little visible detail. Focus on the leaf and retake the photo."
    return image, ""

def predict(model, image):
    square = ImageOps.pad(image,(224,224))
    transform = T.Compose([T.ToTensor(),T.Normalize([.485,.456,.406],[.229,.224,.225])])
    x = transform(square).unsqueeze(0)
    # Work on a local feature tensor, with no shared hooks or parameter gradients.
    with torch.no_grad():
        features = model.features(x) if hasattr(model,'features') else model[:8](x)
    with torch.enable_grad():
        features.requires_grad_()
        if hasattr(model,'features'):
            logits = model.classifier(model.avgpool(features).flatten(1))
        else:
            logits = model[8:](features)
        if not torch.isfinite(logits).all():
            raise ValueError("Invalid model scores.")
        scores = logits.detach().softmax(1)[0]
        gradients = torch.autograd.grad(logits[0,scores.argmax()],features)[0]
    cam = (gradients.mean((2,3),keepdim=True)*features.detach()).sum(1).relu()
    cam = nn.functional.interpolate(cam[:,None],size=(224,224),mode="bilinear",align_corners=False)[0,0]
    if cam.max()<=0:
        return scores, None
    import matplotlib as mpl
    heat = mpl.colormaps["inferno"]((cam/cam.max()).numpy())[:,:,:3]
    overlay = Image.fromarray((np.asarray(square)*.56+heat*255*.44).astype('uint8'))
    return scores, overlay

def decide(ranking, choice, care, issue=""):
    if issue:
        return "Retake photo", issue, {}
    label, score = ranking[0]
    entry = care.get(label)
    if not entry:
        return "Unmapped class", "This label has no matching care entry. Ask a local crop adviser for identification.", {}
    if choice != "Not sure" and choice != entry["crop"]:
        return "Check the crop", "The model suggests another crop. Check your selection and retake the photo.", {}
    if score < .8 or score-ranking[1][1] < .2:
        return "Uncertain", "Photograph one leaf against a plain background. Include the full leaf and try again.", {}
    if entry["category"]=="Healthy":
        return "Healthy appearance", "No supported disease was detected in this photo. Other problems can be missed.", entry
    return "Possible match", "Compare the signs below with your plant. Confirm the cause before treatment.", entry
