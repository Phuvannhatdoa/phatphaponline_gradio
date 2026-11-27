<#
  notify_done.ps1 — Báo "Task Done" trên desktop: nhân vật Tiểu Thiên (avatar báo Done của Đạo Ảnh) hiện ở góc phải dưới (cạnh khay hệ thống),
  kèm âm "ting ting". Admin click vào nhân vật thì ẩn. Chỉ chạy trên máy local, không gửi dữ liệu đi đâu.

  Dùng (RC hoặc Hermes gọi khi xong task):
    powershell -ExecutionPolicy Bypass -File scripts\notify_done.ps1 -Title "T404 Done" -Message "BUG-034 ô Search"
  Tham số: -Title, -Message, -Image (mặc định: ngẫu nhiên trong -MascotDir), -MascotDir (mặc định thư mục Dropbox), -Url (mở khi click phải), -NoSound
#>
param(
  [string]$Title = "Task Done",
  [string]$Message = "",
  [string]$Image = "",
  [string]$MascotDir = "C:\Dropbox\Google Drive 2014\Ico\Tieu Thien AI",
  [string]$Url = "http://127.0.0.1:8080/dashboard/dashboard_process.html",
  [switch]$NoSound,
  [switch]$Child
)

$here = Split-Path -Parent $MyInvocation.MyCommand.Path
# Không truyền -Image: chọn ngẫu nhiên 1 file .png trong -MascotDir (thêm/bớt ảnh trong thư mục là đủ, không sửa code).
# Ưu tiên ảnh chưa hiện trong chu kỳ hiện tại, nên ảnh mới thêm vào sẽ hiện trong vòng 1 chu kỳ.
# Khi đã hiện hết thì bắt đầu chu kỳ mới, và không chọn lại ảnh vừa hiện.
# Trạng thái lưu trong %LOCALAPPDATA%\notify_done\last_mascot.txt (ngoài repo), mỗi dòng 1 tên ảnh.
# Thư mục rỗng hoặc không tồn tại thì dùng tieu_thien_avatar.png trong repo.
if (-not $Image) {
  # Lấy ảnh từ -MascotDir (mặc định: thư mục Dropbox). Không có thì dùng static\notify\mascots trong repo.
  $repoMascots = Join-Path (Split-Path -Parent $here) "static\notify\mascots"
  $mascotDir = if ($MascotDir -and (Test-Path -LiteralPath $MascotDir)) { $MascotDir } else { $repoMascots }
  $stateFile = Join-Path $env:LOCALAPPDATA "notify_done\last_mascot.txt"
  $pool = @(Get-ChildItem -LiteralPath $mascotDir -Filter *.png -File -ErrorAction SilentlyContinue)
  $shown = @()
  try { if (Test-Path -LiteralPath $stateFile) { $shown = @(Get-Content -LiteralPath $stateFile | Where-Object { $_ }) } } catch {}
  $names = @($pool | ForEach-Object { $_.Name })
  $unseen = @($names | Where-Object { $shown -notcontains $_ })
  if ($unseen.Count -eq 0) {
    $last = if ($shown.Count -gt 0) { $shown[-1] } else { "" }
    $shown = @($last)
    $unseen = @($names | Where-Object { $_ -ne $last })
    if ($unseen.Count -eq 0) { $unseen = $names }
  }
  if ($unseen.Count -gt 0) {
    $pick = $unseen | Get-Random
    $Image = Join-Path $mascotDir $pick
    try {
      New-Item -ItemType Directory -Force -Path (Split-Path -Parent $stateFile) | Out-Null
      Set-Content -LiteralPath $stateFile -Value @($shown + $pick) -Encoding UTF8
    } catch {}
  }
  else { $Image = Join-Path $repoMascots "tieu_thien_avatar.png" }
}

# Lần gọi đầu: tự chạy lại ở tiến trình riêng (STA, ẩn cửa sổ console) rồi trả về ngay, không chặn agent.
if (-not $Child) {
  # Mỗi giá trị đặt trong ngoặc kép (có dấu cách / tiếng Việt); bỏ ngoặc kép bên trong để khỏi vỡ tham số.
  function Q([string]$v) { '"' + ($v -replace '"', "'") + '"' }
  $argStr = '-NoProfile -STA -WindowStyle Hidden -ExecutionPolicy Bypass -File ' + (Q $MyInvocation.MyCommand.Path) +
            ' -Title ' + (Q $Title) + ' -Message ' + (Q $Message) + ' -Image ' + (Q $Image) + ' -Url ' + (Q $Url) + ' -Child'
  if ($NoSound) { $argStr += ' -NoSound' }
  Start-Process -FilePath 'powershell.exe' -ArgumentList $argStr -WindowStyle Hidden | Out-Null
  return
}

Add-Type -AssemblyName PresentationFramework, PresentationCore, WindowsBase

$w = New-Object System.Windows.Window
$w.WindowStyle = 'None'; $w.AllowsTransparency = $true; $w.Background = 'Transparent'
$w.Topmost = $true; $w.ShowInTaskbar = $false; $w.ResizeMode = 'NoResize'
$w.SizeToContent = 'WidthAndHeight'; $w.Cursor = 'Hand'; $w.Opacity = 0

$stack = New-Object System.Windows.Controls.StackPanel

# Bong bóng lời thoại
$bubble = New-Object System.Windows.Controls.Border
$bubble.CornerRadius = 12; $bubble.Padding = '12,8,12,8'; $bubble.Margin = '0,0,0,4'
$bubble.Background = New-Object System.Windows.Media.SolidColorBrush ([System.Windows.Media.Color]::FromArgb(235, 22, 28, 45))
$bubble.BorderBrush = New-Object System.Windows.Media.SolidColorBrush ([System.Windows.Media.Color]::FromRgb(245, 158, 11))
$bubble.BorderThickness = 1.5; $bubble.MaxWidth = 280; $bubble.HorizontalAlignment = 'Center'
$tp = New-Object System.Windows.Controls.StackPanel
$t1 = New-Object System.Windows.Controls.TextBlock
$t1.Text = "Tiểu Thiên: ✔ " + $Title; $t1.FontSize = 15; $t1.FontWeight = 'Bold'; $t1.Foreground = '#FBBF24'; $t1.TextWrapping = 'Wrap'
$tp.Children.Add($t1) | Out-Null
if ($Message) {
  $t2 = New-Object System.Windows.Controls.TextBlock
  $t2.Text = $Message; $t2.FontSize = 12.5; $t2.Foreground = '#E5E7EB'; $t2.TextWrapping = 'Wrap'; $t2.Margin = '0,3,0,0'
  $tp.Children.Add($t2) | Out-Null
}
$t3 = New-Object System.Windows.Controls.TextBlock
$t3.Text = "(click để ẩn · chuột phải mở Dashboard)"; $t3.FontSize = 10; $t3.Foreground = '#94A3B8'; $t3.Margin = '0,4,0,0'
$tp.Children.Add($t3) | Out-Null
$bubble.Child = $tp
$stack.Children.Add($bubble) | Out-Null

# Nhân vật
if (Test-Path -LiteralPath $Image) {
  $bmp = New-Object System.Windows.Media.Imaging.BitmapImage
  $bmp.BeginInit(); $bmp.UriSource = New-Object System.Uri ((Resolve-Path -LiteralPath $Image).Path); $bmp.CacheOption = 'OnLoad'; $bmp.EndInit()
  $img = New-Object System.Windows.Controls.Image
  $img.Source = $bmp; $img.Height = 240; $img.HorizontalAlignment = 'Center'
  [System.Windows.Media.RenderOptions]::SetBitmapScalingMode($img, 'HighQuality')
  $stack.Children.Add($img) | Out-Null
}
$w.Content = $stack

# Đặt ở góc phải dưới, ngay trên thanh taskbar (cạnh khay hệ thống)
$w.Add_Loaded({
  $wa = [System.Windows.SystemParameters]::WorkArea
  $w.Left = $wa.Right - $w.ActualWidth - 12
  $w.Top  = $wa.Bottom - $w.ActualHeight - 6
  $fade = New-Object System.Windows.Media.Animation.DoubleAnimation(0, 1, [TimeSpan]::FromMilliseconds(350))
  $w.BeginAnimation([System.Windows.Window]::OpacityProperty, $fade)
  if (-not $NoSound) {
    # Admin chốt 2026-10-15: Task Done thì kêu 3 lần "ting ting"
    for ($k = 0; $k -lt 3; $k++) {
      try { [System.Media.SystemSounds]::Asterisk.Play() } catch {}
      try { [console]::Beep(1568, 110); [console]::Beep(2093, 220) } catch {}
      Start-Sleep -Milliseconds 350
    }
  }
})

# Click trái = ẩn; click phải = mở Dashboard rồi ẩn
$w.Add_MouseLeftButtonUp({ $w.Close() })
$w.Add_MouseRightButtonUp({ try { Start-Process $Url } catch {}; $w.Close() })

$app = New-Object System.Windows.Application
$app.ShutdownMode = 'OnMainWindowClose'
[void]$app.Run($w)
