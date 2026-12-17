"""Inicio de sesión en Google para cargar los datos en BigQuery.

Usa la sesión de la herramienta gcloud, así no hay que descargar ni guardar claves.
"""
from __future__ import annotations

import os
import shutil
import subprocess

from google.oauth2.credentials import Credentials


def credenciales(proyecto: str) -> Credentials:
    """Permiso temporal de la sesión de gcloud (la del perfil GCLOUD_PERFIL, si está definido)."""
    gcloud = shutil.which("gcloud")
    if gcloud is None:
        raise RuntimeError("Falta instalar gcloud: https://cloud.google.com/sdk/docs/install")
    comando = [gcloud, "auth", "print-access-token"]
    if perfil := os.environ.get("GCLOUD_PERFIL"):
        comando.append(f"--configuration={perfil}")
    salida = subprocess.run(comando, capture_output=True, text=True)
    if salida.returncode != 0:
        raise RuntimeError("No hay una sesión de Google iniciada. Los pasos están en el README.")
    return Credentials(salida.stdout.strip(), quota_project_id=proyecto)
