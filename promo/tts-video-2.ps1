# Generira TTS glasove za PALLAS TikTok video #2 (Windows SAPI: Microsoft David Desktop).
# Glas je namjerno dublji/""mudriji"" (odgovara bradi/avataru PALLAS): David, Rate 1, pitch -10%.
# Rezultat: d1r.wav .. d4r.wav (44.1 kHz mono) u istom folderu; njih audio-video-2.py miješa u mix.
# Zahtijeva ffmpeg na PATH-u (ili proslijedi -ff "C:\path\ffmpeg.exe").
param([string]$ff = "ffmpeg")
Add-Type -AssemblyName System.Speech
$dir = Split-Path -Parent $MyInvocation.MyCommand.Path
$syn = New-Object System.Speech.Synthesis.SpeechSynthesizer
$syn.SelectVoice('Microsoft David Desktop')
$syn.Rate = 1
$syn.Volume = 100
$items = @(
  @("d1", "Only one in five gets this."),
  @("d2", "What comes next?"),
  @("d3", "Forty-eight! Add seven, every time."),
  @("d4", "Comment your answer!")
)
foreach ($it in $items) {
  $syn.SetOutputToWaveFile((Join-Path $dir "$($it[0]).wav"))
  $syn.Speak($it[1])
}
$syn.SetOutputToNull()
# SAPI daje 22050 Hz mono; asetrate 0.90 snizuje pitch za ~10%, atempo vraća originalno trajanje.
foreach ($it in $items) {
  & $ff -y -loglevel error -i (Join-Path $dir "$($it[0]).wav") -af "asetrate=22050*0.90,aresample=44100,atempo=1.111" -ac 1 (Join-Path $dir "$($it[0])r.wav")
}
Write-Output "TTS wavs written: d1r.wav .. d4r.wav"
