@echo off
title MyCinema
cd /d "%~dp0"
echo Controllo i componenti (solo la prima volta ci mette un po')...
python -m pip install --quiet --upgrade -r requisiti.txt
start "" pythonw MyCinema.py
