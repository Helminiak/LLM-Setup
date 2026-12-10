$ErrorActionPreference = 'Stop'
$s = Get-Content 'C:\AI\mini-supervisor\data\secrets.json' -Raw | ConvertFrom-Json
$k = $s.model_key
$body = @{
  model = 'bonsai25-pascal-64k'
  messages = @(@{ role = 'user'; content = 'Reply with the single word OK.' })
  max_tokens = 400
  temperature = 0
  reasoning_effort = 'none'
  chat_template_kwargs = @{ enable_thinking = $false }
} | ConvertTo-Json -Depth 6
$sw = [Diagnostics.Stopwatch]::StartNew()
$r = Invoke-RestMethod -Uri 'http://127.0.0.1:5800/v1/chat/completions' -Headers @{ Authorization = "Bearer $k" } -Method Post -Body $body -ContentType 'application/json' -TimeoutSec 300
$sw.Stop()
[pscustomobject]@{
  wall_s = [math]::Round($sw.Elapsed.TotalSeconds, 2)
  content = ($r.choices[0].message.content -replace "`n", ' ').Trim()
  completion_tokens = $r.usage.completion_tokens
  finish = $r.choices[0].finish_reason
} | ConvertTo-Json
