<#
Instalador de Cerebro Vivo (spec 097 §17, fase 4b). Solo Windows 10/11.

Deja listos Git, Python, el arnés (repositorio público forxa-ken/cerebro-vivo) y, si se eligen, las IA (Claude Code, Codex,
Antigravity), y abre la web local del cerebro, donde siguen el inicio de sesión con GitHub y el clonado de proyectos.

Qué hace, en orden (cada paso con tiempo máximo; si uno falla, se detiene y lo dice):
  1. Comprueba Windows 10/11 y winget (si falta winget, explica cómo conseguirlo; no lo instala).
  2. Mira qué hay ya instalado y no lo reinstala. Lo que falta, lo instala con winget por su Id exacto y con versión fijada.
  3. Pregunta la carpeta de trabajo y qué IA instalar (ninguna marcada por defecto). Enseña el plan y pide escribir SI.
  4. Descarga el arnés en CARPETA\cerebro-vivo, sin ejecutar nada de lo descargado (sin hooks, sin submódulos, sin LFS).
  5. Apunta lo que instala en %LOCALAPPDATA%\CerebroVivo\instalacion.json (fuera de git): es lo único que «borrar todo»
     (borrar_todo.bat) borra después. Lo que ya estaba antes se apunta como «ya estaba» y nunca se desinstala.
  6. Abre la web local en el navegador por defecto.
No descarga otros scripts ni guarda contraseñas ni tokens. No lleva firma de pago: el hash publicado junto a la descarga es un
parche frente a una firma de verdad (spec 097 §17).

Uso:  instalar_cerebro.bat                 (pregunta todo)
      instalar_cerebro.bat -Simular        (solo dice qué haría; no instala ni escribe nada)
      instalar_cerebro.bat -Carpeta D:\Proyectos -IA claude,codex
Parámetros solo para pruebas: -SinPreguntas, -NoAbrirWeb, -Winget, -Git, -UrlArnes.
#>
[CmdletBinding()]
param(
    [switch]$Simular,
    [string]$Carpeta = '',
    [string]$IA = $null,
    [ValidateSet('', 'es', 'en')][string]$Idioma = '',
    [switch]$SinPreguntas,
    [switch]$NoAbrirWeb,
    [string]$Winget = 'winget',
    [string]$Git = '',
    [string]$UrlArnes = 'https://github.com/forxa-ken/cerebro-vivo.git'
)

$ErrorActionPreference = 'Stop'

# ---------------------------------------------------------------- lo que se instala (Id exacto de winget y versión fijada)
$VERSIONES = [ordered]@{
    'Git.Git'              = '2.56.1'
    'Python.Python.3.12'   = '3.12.10'
    'Anthropic.ClaudeCode' = '2.1.332'
    'OpenAI.Codex'         = '0.172.0'
    'Google.Antigravity'   = '2.35.2'
}
$NOMBRES = @{ 'Git.Git' = 'Git'; 'Python.Python.3.12' = 'Python 3.12'; 'Anthropic.ClaudeCode' = 'Claude Code'; 'OpenAI.Codex' = 'Codex'; 'Google.Antigravity' = 'Antigravity' }
$SONDAS = @{ 'Git.Git' = 'git'; 'Python.Python.3.12' = 'python'; 'Anthropic.ClaudeCode' = 'claude'; 'OpenAI.Codex' = 'codex' }
$IAS = [ordered]@{ 'claude' = 'Anthropic.ClaudeCode'; 'codex' = 'OpenAI.Codex'; 'antigravity' = 'Google.Antigravity' }
$TIEMPO_LISTA = 120       # segundos para preguntar a winget si algo está instalado
$TIEMPO_INSTALAR = 1200   # segundos por programa (Claude Code descarga ~384 MB)
$TIEMPO_CLONAR = 600      # segundos para descargar el arnés
$REGISTRO = Join-Path (Join-Path $env:LOCALAPPDATA 'CerebroVivo') 'instalacion.json'

# ---------------------------------------------------------------- textos (es/en; las dos tablas con las mismas claves)
$TEXTOS_ES = @{
    titulo            = 'Instalador de Cerebro Vivo (solo Windows 10/11).'
    firma             = 'Este instalador no lleva firma de pago: compara su hash con el publicado en GitHub. Es un parche frente a una firma de verdad.'
    simulando         = 'MODO SIMULACIÓN: no se instala ni se escribe nada.'
    no_windows        = 'Este instalador es solo para Windows 10 u 11.'
    sin_winget        = 'Falta winget (el «Instalador de aplicación» de Microsoft). Instálalo desde Microsoft Store («App Installer») o actualiza Windows, y vuelve a lanzar este instalador. No lo instalo por mi cuenta.'
    registro_danado   = 'El registro de instalación {0} existe pero no se entiende. No lo piso: revísalo o bórralo a mano y vuelve a lanzar.'
    pregunta_carpeta  = 'Carpeta de trabajo para tus proyectos [{0}]: '
    carpeta_mala      = 'La carpeta debe ser una ruta completa (por ejemplo C:\Users\tu\Proyectos) y no la raíz de un disco: {0}'
    ia_mala           = 'IA desconocida: {0}. Valen: claude, codex, antigravity o ninguna.'
    pregunta_ia       = '¿Instalar {0}? (s/N): '
    aviso_claude      = '    Claude Code: al abrirlo pide iniciar sesión y confiar en la carpeta del proyecto (lo decides tú) y arranca en modo automático.'
    aviso_codex       = '    Codex: al abrirlo pide iniciar sesión con tu cuenta de OpenAI.'
    aviso_antigravity = '    Antigravity: es un editor; al abrirlo pide iniciar sesión con tu cuenta de Google.'
    detectando        = 'Mirando qué hay ya instalado...'
    plan              = 'Plan:'
    plan_ya_esta      = '  - {0}: ya está en este ordenador; no se toca.'
    plan_instalar     = '  - {0}: falta; se instala la versión {1} con winget.'
    plan_carpeta      = '  - Crear la carpeta de trabajo {0}.'
    plan_carpeta_hay  = '  - Usar la carpeta de trabajo {0} (ya existe).'
    plan_clonar       = '  - Descargar el arnés (repositorio público cerebro-vivo) en {0}.'
    plan_ya_clonado   = '  - El arnés ya está en {0}; no se descarga otra vez.'
    plan_registro     = '  - Apuntar lo instalado en {0} (es lo único que borra «borrar todo»).'
    plan_web          = '  - Abrir la web local del cerebro en tu navegador.'
    aviso_admin       = 'Aviso: Git pide permiso de administrador (ventana de Windows «¿Permitir cambios?»). Acéptala tú si quieres seguir.'
    aviso_licencias   = 'winget puede pedirte aceptar la licencia de cada programa: léela y decide tú.'
    pregunta_seguir   = 'Escribe SI para empezar (cualquier otra cosa cancela): '
    cancelado         = 'Cancelado. No se ha instalado nada.'
    instalando        = 'Instalando {0} {1}... (tiempo máximo {2} min)'
    instalado         = '  {0}: instalado.'
    fallo_instalar    = 'No se pudo instalar {0} (código {1}). Me detengo. Lo ya instalado queda apuntado en {2}: puedes volver a lanzar el instalador o usar borrar_todo.bat.'
    tiempo_agotado    = 'Tiempo agotado: {0} no terminó en {1} min. Me detengo.'
    sin_git           = 'Git no aparece tras instalarlo. Cierra esta ventana, abre una nueva y vuelve a lanzar el instalador.'
    clonando          = 'Descargando el arnés en {0}...'
    fallo_clonar      = 'No se pudo descargar el arnés (código {0}). Quité la carpeta a medias. Revisa la conexión y vuelve a lanzar el instalador.'
    destino_ajeno     = 'La carpeta {0} ya existe y no es el arnés. No la toco: elige otra carpeta de trabajo o mueve esa.'
    abriendo_web      = 'Abriendo la web local del cerebro en tu navegador. Allí sigue: «Iniciar sesión con GitHub» y elegir qué proyectos traer.'
    sin_python        = 'No encuentro Python para abrir la web. Abre una ventana nueva y lanza {0}.'
    fin               = 'Listo.'
    fin_terminal      = 'Los programas nuevos solo se ven en ventanas de terminal nuevas: cierra esta y abre otra para usarlos.'
    fin_web           = 'Para abrir la web más tarde: {0}'
    fin_borrar        = 'Para dejar este ordenador como estaba: {0}'
}
$TEXTOS_EN = @{
    titulo            = 'Cerebro Vivo installer (Windows 10/11 only).'
    firma             = 'This installer has no paid signature: compare its hash with the one published on GitHub. That is a patch, not a real signature.'
    simulando         = 'SIMULATION MODE: nothing is installed or written.'
    no_windows        = 'This installer is only for Windows 10 or 11.'
    sin_winget        = 'winget (Microsoft "App Installer") is missing. Install it from the Microsoft Store ("App Installer") or update Windows, then run this installer again. I do not install it myself.'
    registro_danado   = 'The install record {0} exists but cannot be read. I will not overwrite it: check it or delete it by hand and run again.'
    pregunta_carpeta  = 'Work folder for your projects [{0}]: '
    carpeta_mala      = 'The folder must be a full path (for example C:\Users\you\Projects) and not the root of a drive: {0}'
    ia_mala           = 'Unknown AI: {0}. Valid: claude, codex, antigravity or none.'
    pregunta_ia       = 'Install {0}? (y/N): '
    aviso_claude      = '    Claude Code: when opened it asks you to sign in and to trust the project folder (your decision) and starts in auto mode.'
    aviso_codex       = '    Codex: when opened it asks you to sign in with your OpenAI account.'
    aviso_antigravity = '    Antigravity: it is an editor; when opened it asks you to sign in with your Google account.'
    detectando        = 'Checking what is already installed...'
    plan              = 'Plan:'
    plan_ya_esta      = '  - {0}: already on this computer; left alone.'
    plan_instalar     = '  - {0}: missing; version {1} is installed with winget.'
    plan_carpeta      = '  - Create the work folder {0}.'
    plan_carpeta_hay  = '  - Use the work folder {0} (it already exists).'
    plan_clonar       = '  - Download the harness (public repository cerebro-vivo) into {0}.'
    plan_ya_clonado   = '  - The harness is already in {0}; it is not downloaded again.'
    plan_registro     = '  - Record what is installed in {0} (the only thing "delete everything" removes).'
    plan_web          = '  - Open the local brain web in your browser.'
    aviso_admin       = 'Note: Git asks for administrator permission (Windows "Allow changes?" window). Accept it yourself if you want to go on.'
    aviso_licencias   = 'winget may ask you to accept the license of each program: read it and decide yourself.'
    pregunta_seguir   = 'Type YES to start (anything else cancels): '
    cancelado         = 'Cancelled. Nothing was installed.'
    instalando        = 'Installing {0} {1}... (time limit {2} min)'
    instalado         = '  {0}: installed.'
    fallo_instalar    = 'Could not install {0} (code {1}). Stopping. What was installed is recorded in {2}: you can run the installer again or use borrar_todo.bat.'
    tiempo_agotado    = 'Time out: {0} did not finish in {1} min. Stopping.'
    sin_git           = 'Git is not found after installing it. Close this window, open a new one and run the installer again.'
    clonando          = 'Downloading the harness into {0}...'
    fallo_clonar      = 'Could not download the harness (code {0}). I removed the half-done folder. Check the connection and run the installer again.'
    destino_ajeno     = 'The folder {0} already exists and is not the harness. I will not touch it: choose another work folder or move that one.'
    abriendo_web      = 'Opening the local brain web in your browser. Continue there: "Sign in with GitHub" and choose which projects to bring.'
    sin_python        = 'Python not found to open the web. Open a new window and run {0}.'
    fin               = 'Done.'
    fin_terminal      = 'New programs are only visible in new terminal windows: close this one and open another to use them.'
    fin_web           = 'To open the web later: {0}'
    fin_borrar        = 'To leave this computer as it was: {0}'
}

if (-not $Idioma) {
    if ((Get-UICulture).Name -like 'es*') { $Idioma = 'es' } else { $Idioma = 'en' }
}
if ($Idioma -eq 'es') { $TX = $TEXTOS_ES } else { $TX = $TEXTOS_EN }

function T([string]$Clave) {
    $t = $script:TX[$Clave]
    if ($args.Count -gt 0) { return ($t -f $args) }
    return $t
}

function Salir([int]$Codigo) {
    exit $Codigo
}

# ---------------------------------------------------------------- programas externos, siempre con tiempo máximo
function Formatear-Argumento([string]$a) {
    if ($a -eq '' -or $a -match '[\s"]') { return '"' + ($a -replace '"', '\"') + '"' }
    return $a
}

function Invocar([string]$Exe, [string[]]$Argumentos, [int]$Segundos, [switch]$Callado) {
    # Devuelve el código de salida, o $null si se agotó el tiempo (entonces se mata el proceso y sus hijos).
    $linea = ($Argumentos | ForEach-Object { Formatear-Argumento $_ }) -join ' '
    $opc = @{ FilePath = $Exe; ArgumentList = $linea; NoNewWindow = $true; PassThru = $true }
    $o = $null; $e = $null
    if ($Callado) {
        $o = [IO.Path]::GetTempFileName(); $e = [IO.Path]::GetTempFileName()
        $opc.RedirectStandardOutput = $o; $opc.RedirectStandardError = $e
    }
    try {
        $p = Start-Process @opc
        $null = $p.Handle
        if (-not $p.WaitForExit($Segundos * 1000)) {
            & taskkill.exe /T /F /PID $p.Id *> $null
            return $null
        }
        $p.WaitForExit()
        return $p.ExitCode
    } finally {
        if ($o) { Remove-Item -LiteralPath $o, $e -Force -ErrorAction SilentlyContinue }
    }
}

function Buscar-Exe([string]$Nombre) {
    $c = Get-Command $Nombre -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($c) { return $c.Source }
    return $null
}

function Buscar-Python {
    # Un Python 3.10 o más nuevo de verdad (no el atajo de Microsoft Store, que solo abre la tienda).
    $candidatos = @(Get-Command python -All -CommandType Application -ErrorAction SilentlyContinue | ForEach-Object { $_.Source })
    $candidatos += (Join-Path $env:LOCALAPPDATA 'Programs\Python\Python312\python.exe')
    foreach ($c in $candidatos) {
        if (-not $c -or $c -like '*\WindowsApps\*' -or -not (Test-Path -LiteralPath $c -PathType Leaf)) { continue }
        try { $v = (& $c --version 2>&1 | Out-String) } catch { continue }
        if ($v -match 'Python 3\.(\d+)' -and [int]$Matches[1] -ge 10) { return $c }
    }
    return $null
}

function Esta-Instalado([string]$Id) {
    # $true si winget lo ve instalado o si su programa ya responde en este ordenador. Corta si winget no contesta a tiempo.
    $c = Invocar $script:EXE_WINGET @('list', '--id', $Id, '-e', '--source', 'winget', '--accept-source-agreements') $TIEMPO_LISTA -Callado
    if ($null -eq $c) { Write-Host (T 'tiempo_agotado' 'winget list' ([int]($TIEMPO_LISTA / 60))); Salir 1 }
    if ($c -eq 0) { return $true }
    $sonda = $SONDAS[$Id]
    if ($sonda -eq 'python') { return [bool](Buscar-Python) }
    if ($sonda -and (Buscar-Exe $sonda)) { return $true }
    return $false
}

# ---------------------------------------------------------------- rutas y clones
function Normalizar-Url([string]$u) {
    if (-not $u) { return '' }
    $u = $u.Trim().ToLowerInvariant().TrimEnd('/')
    if ($u.EndsWith('.git')) { $u = $u.Substring(0, $u.Length - 4) }
    return $u
}

function Leer-Origen([string]$Dir) {
    # Lee el `origin` del texto de .git/config, sin ejecutar git ni nada de la carpeta.
    $cfg = Join-Path $Dir '.git\config'
    if (-not (Test-Path -LiteralPath $cfg -PathType Leaf)) { return $null }
    $dentro = $false
    foreach ($l in Get-Content -LiteralPath $cfg -Encoding UTF8) {
        if ($l -match '^\s*\[') { $dentro = ($l -match '^\s*\[remote\s+"origin"\]') }
        elseif ($dentro -and $l -match '^\s*url\s*=\s*(.+?)\s*$') { return $Matches[1] }
    }
    return $null
}

function Ruta-Valida([string]$Ruta) {
    if (-not $Ruta -or $Ruta -notmatch '^[A-Za-z]:\\') { return $null }   # ruta completa en un disco local (ni «C:», ni red)
    try { $r = [IO.Path]::GetFullPath($Ruta).TrimEnd('\') } catch { return $null }
    if ($r.Length -le 2) { return $null }   # «C:» o «C:\»: la raíz de un disco
    return $r
}

# ---------------------------------------------------------------- registro de instalación (lo único que lee «borrar todo»)
function Leer-Registro {
    if (-not (Test-Path -LiteralPath $REGISTRO -PathType Leaf)) { return $null }
    try { $o = Get-Content -LiteralPath $REGISTRO -Raw -Encoding UTF8 | ConvertFrom-Json } catch { return 'danado' }
    if ($null -eq $o -or $o -isnot [System.Management.Automation.PSCustomObject]) { return 'danado' }
    $r = @{ fecha = $o.fecha; arnes = $o.arnes; carpeta_trabajo = $o.carpeta_trabajo
        clones = (New-Object System.Collections.ArrayList); programas = (New-Object System.Collections.ArrayList) }
    if ($null -ne $o.clones) { foreach ($c in @($o.clones)) { [void]$r.clones.Add($c) } }
    if ($null -ne $o.programas) {
        foreach ($p in @($o.programas)) { [void]$r.programas.Add([ordered]@{ id = [string]$p.id; antes = ($p.antes -ne $false) }) }
    }
    return $r
}

function Nuevo-Registro {
    return @{ fecha = (Get-Date -Format 's'); arnes = $null; carpeta_trabajo = $null
        clones = (New-Object System.Collections.ArrayList); programas = (New-Object System.Collections.ArrayList) }
}

function Guardar-Registro($R) {
    $h = [ordered]@{ version = 1; fecha = $R.fecha }
    if ($R.arnes) { $h.arnes = $R.arnes }
    if ($R.carpeta_trabajo) { $h.carpeta_trabajo = $R.carpeta_trabajo }
    $h.clones = @($R.clones)
    $h.programas = @($R.programas)
    $json = ConvertTo-Json -InputObject $h -Depth 6
    $dir = Split-Path -Parent $REGISTRO
    if (-not (Test-Path -LiteralPath $dir)) { New-Item -ItemType Directory -Path $dir -Force | Out-Null }
    $tmp = $REGISTRO + '.tmp'
    [IO.File]::WriteAllText($tmp, $json, (New-Object System.Text.UTF8Encoding($false)))   # sin BOM: lo lee Python
    Move-Item -LiteralPath $tmp -Destination $REGISTRO -Force
}

function Apuntar-Programa($R, [string]$Id, [bool]$Antes) {
    # Si ya estaba apuntado, se respeta: un programa que puso este instalador en otra vuelta sigue siendo suyo.
    foreach ($p in $R.programas) { if ($p.id -eq $Id) { return } }
    [void]$R.programas.Add([ordered]@{ id = $Id; antes = $Antes })
}

function Preguntar([string]$Texto) {
    if ($SinPreguntas) { return '' }
    return (Read-Host -Prompt $Texto.TrimEnd(' ', ':'))
}

# ================================================================ principal
Write-Host (T 'titulo')
Write-Host (T 'firma')
if ($Simular) { Write-Host (T 'simulando') }

if ($env:OS -ne 'Windows_NT' -or [Environment]::OSVersion.Version.Major -ne 10) { Write-Host (T 'no_windows'); Salir 1 }
$EXE_WINGET = Buscar-Exe $Winget
if (-not $EXE_WINGET) { Write-Host (T 'sin_winget'); Salir 1 }

$reg = Leer-Registro
if ($reg -is [string]) { Write-Host (T 'registro_danado' $REGISTRO); Salir 1 }

# Carpeta de trabajo
$sugerida = Join-Path $env:USERPROFILE 'Proyectos'
if ($reg -and $reg.carpeta_trabajo -and $reg.carpeta_trabajo.ruta) { $sugerida = [string]$reg.carpeta_trabajo.ruta }
if (-not $Carpeta) {
    $Carpeta = Preguntar (T 'pregunta_carpeta' $sugerida)
    if (-not $Carpeta) { $Carpeta = $sugerida }
}
$carpetaOk = Ruta-Valida $Carpeta
if (-not $carpetaOk) { Write-Host (T 'carpeta_mala' $Carpeta); Salir 1 }
$destino = Join-Path $carpetaOk 'cerebro-vivo'

# IA elegidas (ninguna por defecto)
$elegidas = @()
if ($PSBoundParameters.ContainsKey('IA')) {
    foreach ($n in ($IA -split '[,; ]+' | Where-Object { $_ })) {
        $n = $n.ToLowerInvariant()
        if ($n -in @('ninguna', 'none')) { continue }
        if (-not $IAS.Contains($n)) { Write-Host (T 'ia_mala' $n); Salir 1 }
        if ($elegidas -notcontains $IAS[$n]) { $elegidas += $IAS[$n] }
    }
} elseif (-not $SinPreguntas) {
    foreach ($n in $IAS.Keys) {
        Write-Host (T ('aviso_' + $n))
        $resp = Preguntar (T 'pregunta_ia' $NOMBRES[$IAS[$n]])
        if ($resp -and $resp.Trim().ToLowerInvariant() -in @('s', 'si', 'sí', 'y', 'yes')) { $elegidas += $IAS[$n] }
    }
}

# Qué hay ya
Write-Host (T 'detectando')
$faltan = @()
$yaEstan = @()
foreach ($id in (@('Git.Git', 'Python.Python.3.12') + $elegidas)) {
    if (Esta-Instalado $id) { $yaEstan += $id } else { $faltan += $id }
}
$clonar = $true
if (Test-Path -LiteralPath $destino) {
    if ((Normalizar-Url (Leer-Origen $destino)) -eq (Normalizar-Url $UrlArnes) -and (Test-Path -LiteralPath (Join-Path $destino 'manifiesto.json'))) {
        $clonar = $false
    } else {
        Write-Host (T 'destino_ajeno' $destino); Salir 1
    }
}

# Plan
Write-Host ''
Write-Host (T 'plan')
foreach ($id in $yaEstan) { Write-Host (T 'plan_ya_esta' $NOMBRES[$id]) }
foreach ($id in $faltan) { Write-Host (T 'plan_instalar' $NOMBRES[$id] $VERSIONES[$id]) }
if (Test-Path -LiteralPath $carpetaOk) { Write-Host (T 'plan_carpeta_hay' $carpetaOk) } else { Write-Host (T 'plan_carpeta' $carpetaOk) }
if ($clonar) { Write-Host (T 'plan_clonar' $destino) } else { Write-Host (T 'plan_ya_clonado' $destino) }
Write-Host (T 'plan_registro' $REGISTRO)
if (-not $NoAbrirWeb) { Write-Host (T 'plan_web') }
Write-Host ''
if ($faltan -contains 'Git.Git') { Write-Host (T 'aviso_admin') }
if ($faltan.Count -gt 0) { Write-Host (T 'aviso_licencias') }
if ($Simular) { Salir 0 }
if (-not $SinPreguntas) {
    $resp = Preguntar (T 'pregunta_seguir')
    if (-not $resp -or $resp.Trim().ToUpperInvariant() -notin @('SI', 'SÍ', 'YES')) { Write-Host (T 'cancelado'); Salir 2 }
}

# Desde aquí se escribe: el registro va siempre por delante o justo detrás de cada cambio.
if (-not $reg) { $reg = Nuevo-Registro }
foreach ($id in $yaEstan) { Apuntar-Programa $reg $id $true }
Guardar-Registro $reg

foreach ($id in $faltan) {
    Write-Host (T 'instalando' $NOMBRES[$id] $VERSIONES[$id] ([int]($TIEMPO_INSTALAR / 60)))
    $c = Invocar $EXE_WINGET @('install', '--id', $id, '-e', '--version', $VERSIONES[$id], '--source', 'winget', '--accept-source-agreements') $TIEMPO_INSTALAR
    if ($c -eq 0) {
        Apuntar-Programa $reg $id $false
        Guardar-Registro $reg
        Write-Host (T 'instalado' $NOMBRES[$id])
        continue
    }
    # Falló o se agotó el tiempo: si aun así quedó instalado, se apunta como suyo para que «borrar todo» lo conozca.
    if (Esta-Instalado $id) { Apuntar-Programa $reg $id $false; Guardar-Registro $reg }
    if ($null -eq $c) { Write-Host (T 'tiempo_agotado' $NOMBRES[$id] ([int]($TIEMPO_INSTALAR / 60))) }
    else { Write-Host (T 'fallo_instalar' $NOMBRES[$id] $c $REGISTRO) }
    Salir 1
}

# Los programas recién instalados no están en el PATH de esta ventana: se vuelve a leer del sistema.
$env:Path = [Environment]::GetEnvironmentVariable('Path', 'Machine') + ';' + [Environment]::GetEnvironmentVariable('Path', 'User')

if ($clonar) {
    $EXE_GIT = $null
    if ($Git) { $EXE_GIT = Buscar-Exe $Git }
    else {
        $EXE_GIT = Buscar-Exe 'git'
        if (-not $EXE_GIT -and (Test-Path -LiteralPath (Join-Path $env:ProgramFiles 'Git\cmd\git.exe'))) { $EXE_GIT = Join-Path $env:ProgramFiles 'Git\cmd\git.exe' }
    }
    if (-not $EXE_GIT) { Write-Host (T 'sin_git'); Salir 1 }

    $creada = $false
    if (-not (Test-Path -LiteralPath $carpetaOk)) {
        $reg.carpeta_trabajo = [ordered]@{ ruta = $carpetaOk; creada = $true }
        Guardar-Registro $reg
        New-Item -ItemType Directory -Path $carpetaOk -Force | Out-Null
        $creada = $true
    }

    # Mismas protecciones que el clonado de la web (spec 097 §13.7): no se ejecuta nada de lo descargado.
    $cfg = @(@('core.hooksPath', 'NUL'), @('core.fsmonitor', 'false'), @('credential.helper', ''), @('filter.lfs.smudge', ''),
        @('filter.lfs.process', ''), @('filter.lfs.required', 'false'), @('protocol.ext.allow', 'never'))
    $env:GIT_TERMINAL_PROMPT = '0'
    $env:GCM_INTERACTIVE = 'never'
    $env:GIT_CONFIG_COUNT = [string]$cfg.Count
    for ($i = 0; $i -lt $cfg.Count; $i++) {
        Set-Item -Path ('env:GIT_CONFIG_KEY_' + $i) -Value $cfg[$i][0]
        Set-Item -Path ('env:GIT_CONFIG_VALUE_' + $i) -Value $cfg[$i][1]
    }
    Write-Host (T 'clonando' $destino)
    $c = Invocar $EXE_GIT @('clone', '--no-recurse-submodules', $UrlArnes, $destino) $TIEMPO_CLONAR
    Remove-Item -Path 'env:GIT_CONFIG_*', 'env:GIT_TERMINAL_PROMPT', 'env:GCM_INTERACTIVE' -ErrorAction SilentlyContinue

    $bien = ($c -eq 0) -and ((Normalizar-Url (Leer-Origen $destino)) -eq (Normalizar-Url $UrlArnes))
    if (-not $bien) {
        if (Test-Path -LiteralPath $destino) { Remove-Item -LiteralPath $destino -Recurse -Force -ErrorAction SilentlyContinue }
        if ($creada -and -not (Get-ChildItem -LiteralPath $carpetaOk -Force | Select-Object -First 1)) {
            Remove-Item -LiteralPath $carpetaOk -Force -ErrorAction SilentlyContinue
            $reg.carpeta_trabajo = $null
            Guardar-Registro $reg
        }
        if ($null -eq $c) { Write-Host (T 'tiempo_agotado' 'git clone' ([int]($TIEMPO_CLONAR / 60))) }
        else { Write-Host (T 'fallo_clonar' $c) }
        Salir 1
    }
    $reg.arnes = $destino
    Guardar-Registro $reg
}

$web = Join-Path $destino '.brain\guardianes\web.py'
if (-not $NoAbrirWeb) {
    $py = Buscar-Python
    if ($py) {
        Write-Host (T 'abriendo_web')
        Start-Process -FilePath $py -ArgumentList ('"' + $web + '"') -WorkingDirectory $destino | Out-Null
    } else {
        Write-Host (T 'sin_python' (Join-Path $destino 'abrir_web.bat'))
    }
}

Write-Host ''
Write-Host (T 'fin')
if ($faltan.Count -gt 0) { Write-Host (T 'fin_terminal') }
Write-Host (T 'fin_web' (Join-Path $destino 'abrir_web.bat'))
Write-Host (T 'fin_borrar' (Join-Path $destino 'borrar_todo.bat'))
Salir 0
