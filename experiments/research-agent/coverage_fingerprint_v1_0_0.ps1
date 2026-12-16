<#+
.SYNOPSIS
  Deterministic synthetic-only demonstration of pipeline coverage and fingerprint sensitivity.
.DESCRIPTION
  Reads only the co-located synthetic CSV. It does not import project source data,
  learner records, or production modules. All ratios describe this fixture only.
#>
[CmdletBinding()]
param(
    [string]$FixturePath,
    [string]$OutputPath
)

$ErrorActionPreference = 'Stop'
if ([string]::IsNullOrWhiteSpace($FixturePath)) {
    $FixturePath = Join-Path $PSScriptRoot 'fixtures/coverage_fingerprint_v1_0_0.csv'
}
if ([string]::IsNullOrWhiteSpace($OutputPath)) {
    $OutputPath = Join-Path $PSScriptRoot 'results/coverage_fingerprint_v1_0_0.json'
}

function Get-BytesSha256([byte[]]$Bytes) {
    $sha = [System.Security.Cryptography.SHA256]::Create()
    try { return ([BitConverter]::ToString($sha.ComputeHash($Bytes))).Replace('-', '').ToLowerInvariant() }
    finally { $sha.Dispose() }
}

function Get-StringSha256([string]$Value) {
    return Get-BytesSha256 ([System.Text.Encoding]::UTF8.GetBytes($Value))
}

function Get-Value([object]$Row, [string]$Name) {
    $value = $Row.PSObject.Properties[$Name].Value
    if ($null -eq $value) { return '' }
    return [string]$value
}

if (-not (Test-Path -LiteralPath $FixturePath -PathType Leaf)) {
    throw "Synthetic fixture not found: $FixturePath"
}
$rows = @(Import-Csv -LiteralPath $FixturePath)
if ($rows.Count -ne 8) { throw "Expected 8 synthetic question-version rows; found $($rows.Count)." }
if (@($rows | Where-Object { $_.fixture_status -ne 'SYNTHETIC' }).Count -ne 0) {
    throw 'Fixture contains a row not explicitly marked SYNTHETIC.'
}

$expectedVersions = @('synthetic_demo_v1', 'synthetic_demo_v2')
$stageColumns = [ordered]@{
    N03_segmentation = 'N03_segmented'
    N04_topic_mapping = 'N04_topic_label'
    N05_exposure_record = 'N05_exposure_record'
    N06_diagnostic_record = 'N06_diagnostic_label'
    N07_priority_record = 'N07_priority_label'
    N08_intervention_link = 'N08_intervention_id'
}
$coverage = @()
foreach ($version in $expectedVersions) {
    $versionRows = @($rows | Where-Object { $_.source_version -eq $version })
    $expectedN = @($versionRows | Select-Object -ExpandProperty question_id -Unique).Count
    $stages = [ordered]@{}
    foreach ($stage in $stageColumns.Keys) {
        $column = $stageColumns[$stage]
        if ($column -eq 'N03_segmented') {
            $presentN = @($versionRows | Where-Object { $_.$column -eq 'true' }).Count
        } else {
            $presentN = @($versionRows | Where-Object { -not [string]::IsNullOrWhiteSpace([string]$_.$column) }).Count
        }
        $stages[$stage] = [ordered]@{
            present = $presentN
            denominator = $expectedN
            missing = $expectedN - $presentN
        }
    }
    $mapped = @($versionRows | Where-Object { -not [string]::IsNullOrWhiteSpace([string]$_.N04_topic_label) })
    $matched = @($mapped | Where-Object { $_.N04_topic_label -eq $_.expected_topic }).Count
    $coverage += [ordered]@{
        source_version = $version
        synthetic_source_version_hash = Get-StringSha256 (($versionRows | Sort-Object question_id | ForEach-Object { "$($_.question_id)|$($_.excerpt)" }) -join "`n")
        expected_question_versions = $expectedN
        stages = $stages
        synthetic_topic_label_agreement = [ordered]@{
            matched = $matched
            denominator = $mapped.Count
            note = 'Fixture-key agreement only; expected labels are stored with the fixture.'
        }
    }
}

$prefixPattern = '^\s*Q?\d+(?:\.\d+)+\s+'
$numericPattern = '(?<![\w.])-?\d+(?:\.\d+)?(?![\w.])'
$fractionPattern = '(?<!\d)\d+\s*/\s*\d+(?!\d)'
$rawNumericCount = 0
$cleanNumericCount = 0
$leadingMarkerCount = 0
$cleanedMarkerCount = 0
$rawFractionCount = 0
$cleanFractionCount = 0
$caseSensitiveCalculate = 0
$caseInsensitiveCalculate = 0
foreach ($row in $rows) {
    $excerpt = [string]$row.excerpt
    $clean = [regex]::Replace($excerpt, $prefixPattern, '')
    $rawNumericCount += [regex]::Matches($excerpt, $numericPattern).Count
    $cleanNumericCount += [regex]::Matches($clean, $numericPattern).Count
    $rawFractionCount += [regex]::Matches($excerpt, $fractionPattern).Count
    $cleanFractionCount += [regex]::Matches($clean, $fractionPattern).Count
    if ([regex]::IsMatch($excerpt, $prefixPattern)) { $leadingMarkerCount++ }
    if ([regex]::IsMatch($clean, $prefixPattern)) { $cleanedMarkerCount++ }
    if ($excerpt.Contains('Calculate')) { $caseSensitiveCalculate++ }
    if ([regex]::IsMatch($excerpt, 'calculate', [System.Text.RegularExpressions.RegexOptions]::IgnoreCase)) { $caseInsensitiveCalculate++ }
}

$questionIds = @($rows | Select-Object -ExpandProperty question_id -Unique | Sort-Object)
$exactTextDrift = 0
$caseFoldedTextDrift = 0
foreach ($questionId in $questionIds) {
    $pair = @($rows | Where-Object { $_.question_id -eq $questionId } | Sort-Object source_version)
    if ($pair.Count -eq 2) {
        if ((Get-StringSha256 ([string]$pair[0].excerpt)) -ne (Get-StringSha256 ([string]$pair[1].excerpt))) { $exactTextDrift++ }
        if ((Get-StringSha256 ([string]$pair[0].excerpt).ToLowerInvariant()) -ne (Get-StringSha256 ([string]$pair[1].excerpt).ToLowerInvariant())) { $caseFoldedTextDrift++ }
    }
}

$fixtureFullPath = (Resolve-Path -LiteralPath $FixturePath).Path
$scriptFullPath = (Resolve-Path -LiteralPath $MyInvocation.MyCommand.Path).Path
$fixtureHash = (Get-FileHash -Algorithm SHA256 -LiteralPath $fixtureFullPath).Hash.ToLowerInvariant()
$scriptHash = (Get-FileHash -Algorithm SHA256 -LiteralPath $scriptFullPath).Hash.ToLowerInvariant()
$result = [ordered]@{
    study_id = 'SYNTH-FP-COVERAGE-001'
    version = '1.0.0'
    state = 'PROTOTYPE; SYNTHETIC ONLY; no real-world inference'
    observation_grain = 'one synthetic question in one synthetic source-version snapshot'
    source = [ordered]@{
        fixture_file = [IO.Path]::GetFileName($fixtureFullPath)
        fixture_sha256 = $fixtureHash
        script_file = [IO.Path]::GetFileName($scriptFullPath)
        script_sha256 = $scriptHash
        input_rows = $rows.Count
        unique_question_ids = $questionIds.Count
        source_versions = $coverage
    }
    coverage = $coverage
    fingerprint_demo = [ordered]@{
        raw_identifier_prefixed_excerpt_count = $rows.Count
        leading_question_markers_before_cleaning = $leadingMarkerCount
        leading_question_markers_after_cleaning_negative_control = $cleanedMarkerCount
        numeric_tokens_raw = $rawNumericCount
        numeric_tokens_after_leading_id_strip = $cleanNumericCount
        fraction_tokens_raw = $rawFractionCount
        fraction_tokens_after_leading_id_strip = $cleanFractionCount
        case_sensitive_Calculate_hits = $caseSensitiveCalculate
        case_insensitive_calculate_hits = $caseInsensitiveCalculate
        exact_excerpt_hash_drift_question_ids = $exactTextDrift
        casefolded_excerpt_hash_drift_question_ids = $caseFoldedTextDrift
        interpretation = 'Counts are deterministic properties of this authored fixture, not estimates about examination papers.'
    }
    inference_limits = @(
        'Synthetic rows, labels, stage values, and versions are hand-authored; no learner, school, DBE, or live account data were read.',
        'Rows sharing a question_id across versions are paired snapshots, not independent observations.',
        'No sampling uncertainty, causal effect, national prevalence, or tutor efficacy can be estimated.',
        'The stored expected topic label is not an independent gold-standard annotation.'
    )
}

$outputDirectory = Split-Path -Parent $OutputPath
if (-not (Test-Path -LiteralPath $outputDirectory -PathType Container)) {
    New-Item -ItemType Directory -Path $outputDirectory -Force | Out-Null
}
$json = $result | ConvertTo-Json -Depth 10
Set-Content -LiteralPath $OutputPath -Value $json -Encoding utf8
Write-Output $json
