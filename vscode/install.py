"""Install the VS Code extension of this folder: python3 install.py. It needs no npm: a .vsix file is a zip file with two XML files."""

import json
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
CODE = shutil.which("code") or "/Applications/Visual Studio Code.app/Contents/Resources/app/bin/code"
p = json.loads((HERE / "package.json").read_text())
MANIFEST = f"""<?xml version="1.0" encoding="utf-8"?>
<PackageManifest Version="2.0.0" xmlns="http://schemas.microsoft.com/developer/vsx-schema/2011">
<Metadata><Identity Language="en-US" Id="{p['name']}" Version="{p['version']}" Publisher="{p['publisher']}"/><DisplayName>{p['displayName']}</DisplayName><Description>{p['description']}</Description>
<Properties><Property Id="Microsoft.VisualStudio.Code.Engine" Value="{p['engines']['vscode']}"/></Properties></Metadata>
<Installation><InstallationTarget Id="Microsoft.VisualStudio.Code"/></Installation><Dependencies/>
<Assets><Asset Type="Microsoft.VisualStudio.Code.Manifest" Path="extension/package.json" Addressable="true"/></Assets>
</PackageManifest>"""
TYPES = """<?xml version="1.0" encoding="utf-8"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension=".json" ContentType="application/json"/><Default Extension=".js" ContentType="application/javascript"/><Default Extension=".vsixmanifest" ContentType="text/xml"/></Types>"""

with tempfile.TemporaryDirectory() as tmp:
    vsix = Path(tmp) / "shipit-terminal.vsix"
    with zipfile.ZipFile(vsix, "w") as z:
        z.writestr("extension.vsixmanifest", MANIFEST)
        z.writestr("[Content_Types].xml", TYPES)
        for name in ("package.json", "extension.js"):
            z.write(HERE / name, f"extension/{name}")
    sys.exit(subprocess.run([CODE, "--install-extension", str(vsix), "--force"]).returncode)
