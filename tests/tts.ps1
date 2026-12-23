param([string]$names, [string]$dir)
Add-Type -AssemblyName System.Speech
$s = New-Object System.Speech.Synthesis.SpeechSynthesizer
$f = New-Object System.Speech.AudioFormat.SpeechAudioFormatInfo 44100, Sixteen, Mono
$i = 1; Get-Content $names | ForEach-Object { $s.SetOutputToWaveFile((Join-Path $dir ('{0:00}.wav' -f $i)), $f); $s.Speak($_); $i++ }
$s.Dispose()
