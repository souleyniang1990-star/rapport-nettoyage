import os
import tempfile
import requests
from fastapi import FastAPI, UploadFile, File
from fastapi.responses import HTMLResponse
from google import genai

app = FastAPI()

client = genai.Client(api_key=os.environ.get("GEMINI_API_KEY"))

PROMPT_METIER = """
Tu es l'assistant opérationnel d'une société de nettoyage professionnel.
Écoute attentivement cette note vocale (qui peut être en wolof, en pulaar/peul, en français, en hassaniya/arabe courant, ou un mélange de ces langues).
Comprends le contexte terrain et rédige un rapport d'intervention clair, professionnel et bien structuré en français.

Utilise impérativement ce format :

📋 RAPPORT DE SUPERVISION – NETTOYAGE
• Superviseur : [Nom si mentionné, sinon "Non précisé"]
• Site / Client : [Nom du lieu/client mentionné, sinon "Non précisé"]
• État de la prestation : [Conforme ✅ / Problème signalé ⚠️ / En cours ⏳]

1. Travaux effectués :
- [Liste à puces des tâches réalisées : balayage, lavage, vitrerie, désinfection, etc.]

2. Anomalies ou incidents signalés :
- [Problèmes constatés, retards, casse, ou "Aucune anomalie"]

3. Besoins en matériel / produits :
- [Produits manquants, matériel défectueux, ou "Rien à signaler"]

4. Actions / Recommandations :
- [Ce qu'il faut faire pour la suite]

Règles : Sois concis, utilise un vocabulaire professionnel de la propreté et corrige les hésitations orales.
"""

@app.get("/", response_class=HTMLResponse)
async def interface():
    with open("index.html", "r", encoding="utf-8") as f:
        return f.read()

@app.post("/generer-rapport")
async def generer_rapport(audio: UploadFile = File(...)):
    with tempfile.NamedTemporaryFile(delete=False, suffix=".webm") as tmp:
        tmp.write(await audio.read())
        tmp_path = tmp.name

    try:
        fichier_ia = client.files.upload(file=tmp_path)
        reponse = client.models.generate_content(
            model="gemini-3.5-flash-lite",
            contents=[fichier_ia, PROMPT_METIER]
        )

        sheet_url = os.environ.get("GOOGLE_SHEET_URL")
        if sheet_url:
            try:
                requests.post(sheet_url, json={"rapport": reponse.text}, timeout=5)
            except Exception as e:
                print("Erreur envoi Google Sheet :", e)

        return {"rapport": reponse.text}
    except Exception as e:
        return {"rapport": f"Erreur lors de la génération : {str(e)}"}
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)
