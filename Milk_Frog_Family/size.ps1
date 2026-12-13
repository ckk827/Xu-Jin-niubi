# Resize the Viewbox host so drawing and pointer coordinates scale together.
$baseWidth=$window.Width
$baseHeight=$window.Height
$sizeChoices=50,75,100,125,150
$sizeFile=Join-Path $env:LOCALAPPDATA 'Milk_Frog_Family\size.txt'
function Get-FrogSize([string]$path){
 if([IO.File]::Exists($path)){
  try{
   $value=[int][IO.File]::ReadAllText($path)
   if($value -in $sizeChoices){return $value}
  }catch{}
 }
 return 100
}
function Set-FrogSize([int]$percent){
 if($percent -notin $sizeChoices){return}
 $center=$window.Left+$window.Width/2
 $feet=$window.Top+$window.Height*715/760
 $work=Get-FrogWorkArea
 $window.Width=$baseWidth*$percent/100
 $window.Height=$baseHeight*$percent/100
 $window.Left=[math]::Max($work.Left,[math]::Min(($work.Right-$window.Width),($center-$window.Width/2)))
 $window.Top=[math]::Max($work.Top,[math]::Min(($work.Bottom-$window.Height),($feet-$window.Height*715/760)))
 $script:homeX=$window.Left
 foreach($option in $sizeMenu.Items){$option.IsChecked=$option.Tag -eq $percent}
 if(!$Test){
  try{
   [void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($sizeFile))
   [IO.File]::WriteAllText($sizeFile,[string]$percent)
  }catch{Write-Warning 'Unable to save size preference'}
 }
}
$sizeMenu=[Windows.Controls.MenuItem]::new()
$sizeMenu.Header='奶蛙大小'
$initialSize=if($Test){100}else{Get-FrogSize $sizeFile}
foreach($percent in $sizeChoices){
 $option=[Windows.Controls.MenuItem]::new()
 $option.Header=if($percent -eq 100){'100%（默认）'}else{"$percent%"}
 $option.Tag=$percent
 $option.IsCheckable=$true
 $option.IsChecked=$percent -eq $initialSize
 $option.Add_Click({param($sender,$e) Set-FrogSize $sender.Tag})
 [void]$sizeMenu.Items.Add($option)
}
$window.Width=$baseWidth*$initialSize/100
$window.Height=$baseHeight*$initialSize/100
