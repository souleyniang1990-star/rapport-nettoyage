import os
import time
import tempfile
import requests
from fastapi import FastAPI, UploadFile, File
from fastapi.responses import HTMLResponse
from google import genai

app = FastAPI()

client = genai.Client(api_key=os.environ.get("GEMINI_API_KEY"))

PROMPT_METIER = """
Tu es l'assistant opérationnel d'une société de nettoyage professionnel.
Écoute très attentivement cette note vocale (qui peut être en wolof, en pulaar/peul, en hassaniya/arabe dialectal, en français, ou un mélange).
Ne laisse aucun vide : déduis le sens complet à partir du contexte de la propreté et du terrain.

Repères lexicaux utiles pour t'aider à comprendre l'audio :
- Pulaar : "wuppude / laɓɓinde" (nettoyer/laver), "ɓuuɓde / fittude" (balayer), "gollal gasii" (travail terminé), "caɗeele" (problème), "saabu / ndiyam" (savon/eau).
- Hassaniya : "tanzif / ghsil" (nettoyage/lavage), "kens" (balayage), "kamel / khalas" (terminé), "mouchkila" (problème), "saboun / javel" (savon/javel).

Rédige un rapport d'intervention clair, précis et bien structuré en français selon ce format :

📋 RAPPORT DE SUPERVISION – NETTOYAGE
• Superviseur : [Nom si mentionné, sinon "Non précisé"]
• Site / Client : [Nom du lieu/client mentionné, sinon "Non précisé"]
• État de la prestation : [Conforme ✅ / Problème signalé ⚠️ / En cours ⏳]

1. Travaux effectués :
- [Liste à puces détaillée des tâches réalisées]

2. Anomalies ou incidents signalés :
- [Problèmes constatés ou "Aucune anomalie"]

3. Besoins en matériel / produits :
- [Produits manquants, matériel défectueux, ou "Rien à signaler"]

4. Actions / Recommandations :
- [Suite à donner]

Règles : Si un mot est hésitant, appuie-toi sur la logique métier du nettoyage pour restituer l'information fidèlement en français.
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

        # Attendre que le fichier audio soit actif sur les serveurs Google
        while fichier_ia.state.name == "PROCESSING":
            time.sleep(1)
            fichier_ia = client.files.get(name=fichier_ia.name)

        reponse = None
        for tentative in range(3):
            try:
                reponse = client.models.generate_content(
                    model="gemini-3.5-flash",
                    contents=[fichier_ia, PROMPT_METIER]
                )
                break
            except Exception as err:
                if "503" in str(err) and tentative < 2:
                    time.sleep(2)
                else:
                    raise err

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
