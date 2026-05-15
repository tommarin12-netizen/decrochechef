@echo off
REM Script de déploiement Décroche Chef (Windows)
REM Usage : deploy.bat "message du commit"

setlocal

set "MSG=%~1"
if "%MSG%"=="" set "MSG=Mise a jour Decroche Chef"

echo.
echo ============================================================
echo   Decroche Chef - Deploiement
echo ============================================================
echo.

REM Verifier git
where git >nul 2>nul
if errorlevel 1 (
    echo [ERREUR] Git n'est pas installe. Telecharger : https://git-scm.com
    pause
    exit /b 1
)

REM Initialiser le repo si necessaire
if not exist ".git" (
    echo Initialisation du repo Git...
    git init
    git branch -M main
    echo.
    echo IMPORTANT : creez un repo prive sur GitHub, puis :
    echo   git remote add origin https://github.com/VOUS/decroche-chef.git
    echo Puis relancez ce script.
    pause
    exit /b 0
)

echo [1/4] Verification du statut...
git status --short
echo.

echo [2/4] Ajout des fichiers modifies...
git add .
echo.

echo [3/4] Commit avec le message : "%MSG%"
git commit -m "%MSG%"
echo.

echo [4/4] Push vers GitHub (Railway redeploiera automatiquement)...
git push origin main
echo.

echo ============================================================
echo   Deploiement lance ! Railway va construire et publier.
echo   Aller sur https://railway.app pour voir le statut.
echo ============================================================
pause
endlocal
