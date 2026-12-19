# LeafCare | Manual build guide for Mac and Colab

Work through one stage at a time. Use the ZIP as a reference if you prefer to create each file yourself. For a fully manual build, make a clean folder, copy requirements.txt, create the directories below, then type each notebook section into a new notebook with the same filename. Copy the app files only at stage 6. Keep the original download until the final app is tested.

## 1. Prepare your workspace on the Mac

Extract the ZIP into Documents. If LeafCare already exists, use LeafCareManual and adjust the first command. Never replace existing work. In Terminal run these commands from the extracted folder.

```bash
cd ~/Documents/LeafCare
mkdir -p notebooks data/raw data/manifests app knowledge artifacts reports
python3 --version
python3 -m venv --prompt LeafCare .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m ipykernel install --user --name leafcare --display-name "Python (LeafCare)"
python -m notebook
```

Use Python 3.11 or 3.12 for this guide. If your Mac has a different default, substitute python3.11 or python3.12 when creating the environment. If you use conda, deactivate the active environment first. The .venv keeps this project's packages separate. The registered kernel makes Jupyter use that Python. Keep the terminal running. For additional commands open another tab with Command + T and run the cd and source commands again.

## 2. Identify your dataset before copying anything

Unzip your downloaded dataset in Finder. Find a folder where each immediate subfolder is a class and opening one class shows actual image files. If your download contains raw/color, raw/grayscale and raw/segmented, use only color. Keep leaf_grouping for later. A smaller Kaggle version may have a PlantVillage folder with fewer categories. Only its actual classes can be learned.

Choose one method.

- Move or copy the color folder to data/raw/ so the final shape is data/raw/color/CLASS_NAME/image.jpg.
- Save storage by leaving it in Downloads. Select the folder in Finder and press Option + Command + C. In notebook 01 replace the RAW assignment with RAW = Path("/your/copied/path"). Keep the quotation marks. Choose the parent of all classes.
- If you see train, valid and test folders, pause before splitting. Keep the supplied split. This starter expects unsplit class folders. Do not merge existing splits or mix augmented variants.

## 3. Run notebooks/01_prepare.ipynb locally

Select Python (LeafCare). Use Shift + Enter for each cell. The first printed path should end in .venv/bin/python. Check the folder count and first five class names. If you see only one folder or a list containing color and grayscale, move RAW one level deeper.

Read bad.csv and duplicates.csv under data/manifests after the audit. Empty files with just column names are fine. Conflicting identical images are excluded. Investigate exclusions before trusting the scores. This starter handles exact duplicates only.

For a defensible comparison, map the original dataset's grouping metadata into data/manifests/leaf_ids.csv. Use the exact image paths relative to RAW and the same global ID for every view of one physical leaf. Never assign physical IDs by guessing. Without metadata you can practice, but label the resulting split provisional. The split is roughly 67% training, 13% validation and 20% test. This is a new split, so published scores on other splits are not directly comparable.

Review counts.png and the image gallery. Train images teach the model, validation images help choose it, and the final test estimates performance on unseen examples. The last cell builds training_input.zip in the project root. Keep it private. Do not add it to Git.

## 4. Train locally or on Colab

On your Mac open 02_train_evaluate.ipynb in Python (LeafCare). Run sections 1–4 with SMOKE=True. This extracts a copy into data/training_cache and needs extra disk space. For full local CPU training change SMOKE to False, rerun sections 2–4 then run section 5. The model goes directly to artifacts/leafcare.pt. Skip the Drive steps when working locally.

### Optional Google Colab route

1. In Google Drive create My Drive/LeafCare and upload training_input.zip. Wait until the upload is complete.
2. Open https://colab.research.google.com/ and upload notebooks/02_train_evaluate.ipynb. Choose a GPU runtime if available. Allow the notebook to mount your Drive after reviewing its code.
3. Run sections 1 through 4 with SMOKE=True. The expected batch shape is [16, 3, 224, 224] for a full batch. Smoke mode checks wiring and writes no deployable model.
4. Change SMOKE to False. Rerun sections 2 through 4. Full training needs internet for the initial EfficientNet weights. Keep the runtime active. This starter saves best weights but does not resume optimizer state. Back up previous full outputs before repeating training.
5. Compare validation macro-F1 and learning curves. A widening gap between training and validation scores may suggest overfitting. Choose based on validation only. Run section 5 once when ready.
6. In My Drive/LeafCare/full download leafcare.pt into your Mac project's artifacts directory. Copy metrics.csv, confusion.png and training curves into reports. Only load weights you created or trust.

## 5. Interpret results

Read metrics.csv. Precision asks how often predictions of a class are correct. Recall asks how many real cases of the class were found. Macro-F1 gives every class equal weight. In confusion.png each row is a true class and each column a prediction. Inspect the largest off-diagonal cells. Check how often affected leaves are called healthy. Test separately on independently labeled phone photos before claiming field accuracy.

## 6. Build and launch the local app

Read app/report.py first. It takes lines of text and produces PDF bytes in memory. app/app.py reconstructs the winning network, loads its weights, applies the same deterministic transform as validation and sends the same result lines to the screen and PDF.

```bash
cd ~/Documents/LeafCare
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m streamlit run app/app.py
```

Open the Local URL printed by Streamlit. Test a clear photo, a poor photo, a healthy leaf and an unsupported object. Confirm that changing the input clears the previous report. Download and open a PDF. Stop the server with Control + C. For later sessions repeat the cd, source and streamlit commands.

## 7. Build the care library manually

Expand Coverage in the app. Copy the exact spelling of each affected label. knowledge/care.json contains one example for tomato early blight based on University of Minnesota Extension guidance. For each additional label, verify the crop and condition using a university extension or government agricultural page. Add a comma after the previous entry and a new object with today, prevention and source. Use a complete HTTPS URL. Verify the page actually supports both statements. Keep unknown entries unavailable. Never infer chemical doses from a photo. Run python -m json.tool knowledge/care.json to check syntax. Reload and confirm that the missing list shrinks. Record regional applicability and review dates separately before publishing.

## 8. Portfolio checklist

Document actual class counts, split method, exclusions, hardware, confusion matrix, best validation score, test results and limitations. Keep raw data, private reports, .venv and weights out of Git. The included .gitignore helps. Check git status before each commit.

This is a teaching prototype. Its 0.80 score and 0.20 margin rules are demonstration settings. Tune on validation data and evaluate false acceptance before real use. A high score can still be wrong. Remaining extensions from the full project prompt include verified care coverage for every affected label, automatic physical-leaf metadata import, near-duplicate review, calibrated uncertainty, Grad-CAM, field evaluation and richer reports. Do not treat a prototype as a diagnosis.
