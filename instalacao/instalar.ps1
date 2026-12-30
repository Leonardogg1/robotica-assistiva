# Cria o Ubuntu 20.04 do projeto no WSL2 e instala tudo nele.
# Uso: powershell -ExecutionPolicy Bypass -File instalacao\instalar.ps1
$env:WSL_UTF8 = '1'
$nome   = 'Robotica'
$imagem = "$HOME\WSL\downloads\ubuntu-20.04.6-wsl-amd64.wsl"
$url    = 'https://releases.ubuntu.com/focal/ubuntu-20.04.6-wsl-amd64.wsl'
$sha    = 'a9073f3726aab9661076506603706eadf284b80a791dec3adfde8e1989906fa4'
$projeto = Split-Path $PSScriptRoot -Parent

if ((wsl.exe --list --quiet) -notcontains $nome) {
    if (-not (Test-Path $imagem)) {
        New-Item -ItemType Directory -Force (Split-Path $imagem) | Out-Null
        curl.exe -fL -o $imagem $url
    }
    if ((Get-FileHash $imagem -Algorithm SHA256).Hash -ne $sha) { throw 'Imagem do Ubuntu corrompida' }
    wsl.exe --import $nome "$HOME\WSL\$nome" $imagem --version 2
    if ($LASTEXITCODE -ne 0) { throw 'Falha ao criar o Ubuntu. O PC ja foi reiniciado?' }
}
wsl.exe -d $nome -u root --cd $projeto -- bash ./instalacao/setup_ubuntu.sh
if ($LASTEXITCODE -ne 0) { throw 'A instalacao dentro do Ubuntu falhou; veja a mensagem acima' }
wsl.exe --terminate $nome
Write-Host "Pronto. Para abrir o Ubuntu: wsl -d $nome --cd ~"
