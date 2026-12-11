param([Parameter(Mandatory=$true)][string]$PromptDirectory)
$ErrorActionPreference='Stop'
$directory=(Resolve-Path -LiteralPath $PromptDirectory).Path
$manifest=Get-Content -LiteralPath (Join-Path $directory 'prompts.json') -Raw -Encoding utf8 | ConvertFrom-Json
$voice=New-Object -ComObject SAPI.SpVoice
$english=@($voice.GetVoices() | Where-Object {$_.GetAttribute('Language') -match '(^|;)409(;|$)'})
if(!$english.Count){throw 'An English (US) SAPI voice is required to generate these offline prompts.'}
$voice.Voice=$english[0]
$voice.Rate=0
$voice.Volume=100
$count=0
foreach($entry in $manifest.PSObject.Properties){
    if([IO.Path]::GetFileName($entry.Name) -ne $entry.Name){throw 'Invalid audio filename'}
    $path=Join-Path $directory $entry.Name
    if(Test-Path -LiteralPath $path){continue}
    $stream=New-Object -ComObject SAPI.SpFileStream
    $stream.Format.Type=22
    try{
        $stream.Open($path,3,$false)
        $voice.AudioOutputStream=$stream
        $null=$voice.Speak([string]$entry.Value)
    }finally{
        $stream.Close()
    }
    $count++
}
Write-Output "Generated $count English WAV prompts."
