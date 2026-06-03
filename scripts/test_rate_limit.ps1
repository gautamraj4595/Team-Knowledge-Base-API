param(
    [string]$BaseUrl = "http://127.0.0.1:8000/api/v1",
    [ValidateSet("register", "login")]
    [string]$Endpoint = "register",
    [int]$Attempts = 11
)

if ($Attempts -lt 1) {
    throw "Attempts must be at least 1."
}

switch ($Endpoint) {
    "register" {
        $uri = "$BaseUrl/auth/register"
        $body = @{
            email = "limit@example.com"
            password = "password123"
            display_name = "Limiter"
            bio = "Rate limit test"
        } | ConvertTo-Json
        $expected = "Expected: request 1 => 201, requests 2-10 => 409, request 11 => 429."
    }
    "login" {
        $uri = "$BaseUrl/auth/login"
        $body = @{
            username = "reader@example.com"
            password = "wrong-password"
        } | ConvertTo-Json
        $expected = "Expected: requests 1-10 => 401, request 11 => 429."
    }
}

Write-Host "Testing $Endpoint rate limiting against $uri"
Write-Host $expected
Write-Host ""

1..$Attempts | ForEach-Object {
    $attempt = $_

    try {
        $response = Invoke-WebRequest -Method Post -Uri $uri -ContentType "application/json" -Body $body
        Write-Host ("Request {0}: {1}" -f $attempt, [int]$response.StatusCode)
    } catch {
        $statusCode = $_.Exception.Response.StatusCode.value__
        Write-Host ("Request {0}: {1}" -f $attempt, $statusCode)

        if ($statusCode -eq 429) {
            try {
                $reader = New-Object System.IO.StreamReader($_.Exception.Response.GetResponseStream())
                $responseBody = $reader.ReadToEnd()
                if ($responseBody) {
                    Write-Host "429 response body: $responseBody"
                }
            } catch {
            }
        }
    }
}
