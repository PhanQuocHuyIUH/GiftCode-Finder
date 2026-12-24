# Screenshots of one Neo Monsters Monster Shop section, from the game running in an
# Android emulator on the user's Windows computer (MuMu Player, through its ADB).
# Run it on that computer (e.g. from a Claude session linked to it by Remote Control),
# with the section already open in the game; then read the pictures and update
# data/neo_shop.json. It only taps the element tabs in the right-hand column and the
# next-page arrow, never a BUY button. Coordinates are for a 1920x1080 game screen.
#   Limited Mythic: -TabY 343,458,573,688,805,920 -Pages 2   (6 element tabs)
#   Legendary / Super Epic & Below: -Pages 8; Other: -Pages 3; Mythic: one page
# Section buttons on the shop's first screen (x 1012): Limited Mythic 280, Mythic 402,
# Legendary 527, Super Epic & Below 653, Other 777; close a section with (1850, 80).
# Tapping a monster's picture (not BUY) opens its info screen, to read a hidden name.
# Egg screen (banners): right arrow (1845, 740) to the next banner, INFO (183, 866) for its
# hatch period and featured monsters, LIST (183, 963) for the odds (tabs at y 115). Never
# tap a Hatch button.
param(
    [Parameter(Mandatory)] [string] $Prefix,
    [int[]] $TabY = @(),
    [int] $Pages = 2,
    [int] $TabX = 1840,
    [int] $NextX = 1665,
    [int] $NextY = 1005,
    [string] $Adb = 'D:\Apps\MuMuPlayerGlobal\nx_main\adb.exe',
    [string] $Device = 'emulator-5556'
)

function Save-Shot([string] $Name) {
    & $Adb -s $Device shell screencap -p /sdcard/neo_shot.png | Out-Null
    & $Adb -s $Device pull /sdcard/neo_shot.png (Join-Path $PSScriptRoot "$Name.png") | Out-Null
    "saved $Name.png"
}

function Send-Tap([int] $X, [int] $Y) {
    & $Adb -s $Device shell input tap $X $Y
    Start-Sleep -Milliseconds 1800
}

$tabs = if ($TabY.Count) { $TabY } else { @(0) }
$t = 0
foreach ($y in $tabs) {
    $t++
    if ($y -gt 0) { Send-Tap $TabX $y }
    for ($p = 1; $p -le $Pages; $p++) {
        if ($p -gt 1) { Send-Tap $NextX $NextY }
        Save-Shot ('{0}_t{1}_p{2}' -f $Prefix, $t, $p)
    }
}
