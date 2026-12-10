param([int]$Max = 8, [string]$Mode = 'on')
$ErrorActionPreference = 'Stop'
$s = Get-Content 'C:\AI\mini-supervisor\data\secrets.json' -Raw | ConvertFrom-Json
$body = @{
  model = 'bonsai25-pascal-64k'
  messages = @(@{ role = 'user'; content = 'Reply with the single word OK.' })
  max_tokens = $Max
  temperature = 0
}
if ($Mode -eq 'off') {
  $body.reasoning_effort = 'none'
  $body.chat_template_kwargs = @{ enable_thinking = $false }
}
$sw = [Diagnostics.Stopwatch]::StartNew()
$r = Invoke-RestMethod -Uri 'http://127.0.0.1:5800/v1/chat/completions' -Headers @{ Authorization = "Bearer $($s.model_key)" } -Method Post -Body ($body | ConvertTo-Json -Depth 6) -ContentType 'application/json' -TimeoutSec 300
$sw.Stop()
[pscustomobject]@{
  max_tokens = $Max
  mode = $Mode
  wall_s = [math]::Round($sw.Elapsed.TotalSeconds, 2)
  content = ($r.choices[0].message.content -replace "`n", ' ').Trim()
  completion_tokens = $r.usage.completion_tokens
  finish = $r.choices[0].finish_reason
} | ConvertTo-Json
