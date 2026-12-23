# Windows' offline recogniser with a closed list: which word of the dictionary is it? hear.ps1 <folder> <part> <parts>
param([string]$dir, [int]$part = 0, [int]$parts = 1)
Add-Type -AssemblyName System.Speech
$names = (Get-Content (Join-Path $dir 'names.txt'))
$r = New-Object System.Speech.Recognition.SpeechRecognitionEngine ([System.Globalization.CultureInfo]'en-US')
$c = New-Object System.Speech.Recognition.Choices
$names | Select-Object -Unique | ForEach-Object { $c.Add($_) }
$b = New-Object System.Speech.Recognition.GrammarBuilder; $b.Culture = $r.RecognizerInfo.Culture; $b.Append($c)
$r.LoadGrammar((New-Object System.Speech.Recognition.Grammar $b))
for ($i = 0; $i -lt $names.Count; $i++) {
  if ($i % $parts -ne $part) { continue }
  $r.SetInputToWaveFile((Join-Path $dir ('{0:00}.wav' -f ($i + 1))))
  $x = $null; try { $x = $r.Recognize([TimeSpan]::FromSeconds(4)) } catch {}
  $alts = if ($x) { ($x.Alternates | Select-Object -First 4 | ForEach-Object { $_.Text }) -join '/' } else { '' }
  "{0}`t{1}`t{2}" -f $names[$i], $(if ($x) { $x.Text } else { '-' }), $alts
}
$r.Dispose()
