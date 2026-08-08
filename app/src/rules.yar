rule Suspicious_Strings
{
    meta:
        description = "Detects common suspicious keywords in file content"

    strings:
        $s1 = "eval(" nocase
        $s2 = "powershell -enc" nocase
        $s3 = "base64_decode" nocase

    condition:
        any of them
}
