@echo off
rem ---------------------------------------------------------------------------------
rem  Build QualiLens on THIS Windows PC (use Python 3.8, 64-bit, for Windows 7).
rem  Run it from the "qualilens" project folder.  Result: dist\QualiLens\QualiLens.exe
rem ---------------------------------------------------------------------------------
setlocal
python --version || goto :nopython
python -m pip install --upgrade pip
pip install -r requirements.txt || goto :err
python -W ignore -m unittest discover -s tests || goto :err
for /f "delims=" %%i in ('python -c "import docx,os;print(os.path.dirname(docx.__file__))"') do set DOCXDIR=%%i
pyinstaller --noconfirm --clean --name QualiLens --windowed --icon assets\icon.ico --collect-data docx --collect-data openpyxl --add-data "assets;assets" --add-data "%DOCXDIR%\parts;docx\parts" main.py || goto :err
echo.
echo DONE.  Start the program with:  dist\QualiLens\QualiLens.exe
echo Copy the whole dist\QualiLens folder to any other Windows 7 PC to use it there.
goto :eof
:nopython
echo Python was not found. Install Python 3.8.10 (64-bit) from python.org and tick "Add Python to PATH".
pause & exit /b 1
:err
echo.
echo BUILD FAILED - see the messages above.
pause & exit /b 1
