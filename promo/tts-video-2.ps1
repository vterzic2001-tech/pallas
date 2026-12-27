# Generira TTS glasove za PALLAS TikTok video #2 (Windows SAPI: Microsoft Zira Desktop).
# Rezultat: vo1r.wav .. vo4r.wav (44.1 kHz mono) u istom folderu; njih audio-video-2.py miješa u mix.
# Zahtijeva ffmpeg na PATH-u (ili prilagodi $ff).
param([string]$ff = "ffmpeg")
Add-Type -AssemblyName System.Speech
$dir = Split-Path -Parent $MyInvocation.MyCommand.Path
$syn = New-Object System.Speech.Synthesis.SpeechSynthesizer
$syn.SelectVoice('Microsoft Zira Desktop')
$syn.Rate = 2
$syn.Volume = 100
$items = @(
  @("vo1", "Only one in five gets this."),
  @("vo2", "What comes next?"),
  @("vo3", "Forty-eight! Add seven, every time."),
  @("vo4", "Comment your answer!")
)
foreach ($it in $items) {
  $syn.SetOutputToWaveFile((Join-Path $dir "$($it[0]).wav"))
  $syn.Speak($it[1])
}
$syn.SetOutputToNull()
foreach ($it in $items) {
  & $ff -y -loglevel error -i (Join-Path $dir "$($it[0]).wav") -ar 44100 -ac 1 (Join-Path $dir "$($it[0])r.wav")
}
Write-Output "TTS wavs written: vo1r.wav .. vo4r.wav"
