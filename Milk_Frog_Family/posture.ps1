# Artwork coordinates share a baseline of 715. Move the existing eyelids and
# pupils with the face so all interactions use the same controls in both poses.
$standing=$window.FindName('standing')
$seated=$window.FindName('seated')
$standingScale=$window.FindName('standingScale')
$seatScale=$window.FindName('seatScale')
$eyeLayer=$window.FindName('eyes')
$eyeMatrix=[Windows.Media.MatrixTransform]::new()
$eyeLayer.RenderTransform=$eyeMatrix
# Correct the sprite once at load time. The foot panels reuse this material.
# RGB offsets sampled at corresponding heights of the V2 and V1.2 renders.
Add-Type -TypeDefinition @"
using System;
public static class FrogSkin {
    static readonly int[,] bands = {
        // source y, red, green (centre), green (sides), blue
        {  52, 5,19,14,  3}, { 140, 5,18,13,  2},
        { 215, 5,15, 6, -5}, { 320, 5,12, 6, -8},
        { 380, 5,10, 8, -9}, { 478, 4, 5,12,-14},
        { 535, 6,11,10, -6}, { 615, 5, 7,10,-16},
        { 710, 5,14,14,-10}, { 800, 5,13,12,-12},
        { 885, 4,10,11,-11}, { 960, 4, 8, 9,-12},
        {1120, 4, 6, 9,-15}, {1254, 3, 5, 7,-14}
    };
    static byte Clamp(double v) { return (byte)Math.Max(0,Math.Min(255,v+0.5)); }
    public static void Match(byte[] pixels,int width,int height) {
        int k=0;
        for(int y=0;y<height;y++) {
            double row=1254.0*y/height;
            while(k+2<bands.GetLength(0) && row>bands[k+1,0]) k++;
            double t=Math.Max(0,(row-bands[k,0])/(bands[k+1,0]-bands[k,0]));
            double[] d=new double[5];
            for(int j=1;j<=4;j++) d[j]=bands[k,j]*(1-t)+bands[k+1,j]*t;
            for(int x=0,i=y*width*4;x<width;x++,i+=4) {
                int b=pixels[i],g=pixels[i+1],r=pixels[i+2];
                // Preserve cutout edges, green eyes, dark mouth and contact shadows.
                if(pixels[i+3]<180 || r<=g || g<=b || g<105) continue;
                double w=Math.Min(1,(g-105)/75.0)*Math.Min(1,(r-g)/12.0);
                double side=Math.Min(1,Math.Abs(x*2.0/width-1)*1.85);
                pixels[i]=Clamp(b+w*d[4]);
                pixels[i+1]=Clamp(g+w*(d[2]+(d[3]-d[2])*side));
                pixels[i+2]=Clamp(r+w*d[1]);
                if(pixels[i+3]>=252) pixels[i+3]=255;
            }
        }
    }
}
"@
function Get-FrogSeatTexture {
 $source=[Windows.Media.Imaging.BitmapImage]::new([uri](Join-Path $PSScriptRoot 'milk-frog-sitting-v1.2.png'))
 $format=[Windows.Media.PixelFormats]::Bgra32
 $texture=[Windows.Media.Imaging.FormatConvertedBitmap]::new($source,$format,$null,0)
 $stride=4*$texture.PixelWidth
 $pixels=[byte[]]::new($stride*$texture.PixelHeight)
 $texture.CopyPixels($pixels,$stride,0)
 [FrogSkin]::Match($pixels,$texture.PixelWidth,$texture.PixelHeight)
 $result=[Windows.Media.Imaging.BitmapSource]::Create($texture.PixelWidth,$texture.PixelHeight,96,96,$format,$null,$pixels,$stride)
 $result.Freeze()
 return $result
}
$window.FindName('sitArt').Source=Get-FrogSeatTexture
Add-Type -Path (Join-Path $PSScriptRoot 'PostureRig.cs')
$transition=$window.FindName('transition')
$frameScale=[Windows.Media.ScaleTransform]::new(1,1,379,715)
$transition.RenderTransform=$frameScale
$poseFrames=@{}
function Get-FrogSkinPixels($layer){
 $layer.Visibility='Visible'
 $layer.UpdateLayout()
 $surface=[Windows.Media.Imaging.RenderTargetBitmap]::new(379,380,48,48,[Windows.Media.PixelFormats]::Pbgra32)
 $surface.Render($layer)
 $data=[byte[]]::new(379*380*4)
 $surface.CopyPixels($data,379*4,0)
 return ,$data
}
function Initialize-FrogRig {
 if($script:postureRig){return}
 $a=Get-FrogSkinPixels $standing
 $b=Get-FrogSkinPixels $seated
 $seated.Visibility='Collapsed'
 $script:postureRig=[PostureRig]::new($a,$b)
}
$script:sitting=$false
$script:seatAmount=0
$postureTimer=[Windows.Threading.DispatcherTimer]::new()
$postureTimer.Interval=[timespan]::FromMilliseconds(16)

function Set-FrogPostureFrame([double]$p,[double]$dip){
 $script:seatAmount=$p
 $height=641-61*$p-$dip
 $standingScale.ScaleY=$height/641
 $seatScale.ScaleY=$height/580
 $spread=1+$dip*.00085
 $standingScale.ScaleX=$spread
 $seatScale.ScaleX=$spread
 $standing.Visibility=if($p -eq 0){'Visible'}else{'Collapsed'}
 $seated.Visibility=if($p -eq 1){'Visible'}else{'Collapsed'}
 $frame=[int][math]::Round(32*$p)
 $transition.Visibility=if($p -gt 0 -and $p -lt 1){'Visible'}else{'Collapsed'}
 if($transition.Visibility -eq 'Visible'){
  if(!$poseFrames.ContainsKey($frame)){
   $pixels=$script:postureRig.Frame($frame/32.0)
   $surface=[Windows.Media.Imaging.BitmapSource]::Create(379,380,48,48,[Windows.Media.PixelFormats]::Pbgra32,$null,$pixels,1516)
   $surface.Freeze()
   $poseFrames[$frame]=$surface
  }
  $transition.Source=$poseFrames[$frame]
  $frameScale.ScaleX=$spread
  $frameScale.ScaleY=$height/(641-61*$frame/32.0)
 }
 $ex=(1-.112*$p)*$spread
 $ey=(1-.166*$p)*$height/(641-61*$p)
 $eyeY=715-(514-48*$p)*$height/(641-61*$p)
 $eyeMatrix.Matrix=[Windows.Media.Matrix]::new($ex,0,0,$ey,(379-379*$ex),($eyeY-201*$ey))
 [Windows.Controls.Canvas]::SetTop($heart,(67+52*$p))
 [Windows.Controls.Canvas]::SetTop($dream,(52*$p))
}
function Start-FrogPosture([bool]$sit,[int]$walkAfter=0){
 if($postureTimer.IsEnabled -or $script:sitting -eq $sit){return}
 Reset-FrogRest
 if($clock.ElapsedMilliseconds -lt $script:busyUntil){return}
 Complete-FrogTilt
 Initialize-FrogRig
 $script:pendingTouch=''
 $script:postureStart=$clock.ElapsedMilliseconds
 $script:busyUntil=[long]::MaxValue
 $script:walkAfter=$walkAfter
 $script:hoverStart=-1
 $script:nextGlance=$clock.ElapsedMilliseconds+18000
 $blink=if($sit){260}else{435}
 Start-FrogMotion $lid $sy @(0,$lid.ScaleY,($blink-125),1,$blink,0,($blink+80),0,($blink+230),1)
 Start-FrogMotion $closed $alpha @(0,0,($blink-30),0,$blink,1,($blink+80),1,($blink+120),0)
 $postureTimer.Start()
}
function Update-FrogPosture {
 if(!$postureTimer.IsEnabled){return}
 $ms=$clock.ElapsedMilliseconds-$script:postureStart
 # Settle after sitting; lean down first to push up when standing.
 if(!$script:sitting){
  $u=[math]::Min(1.0,$ms/530.0)
  $p=$u*$u*(3-2*$u)
  $dip=if($ms -lt 530){19*$p*$p}else{19*[math]::Exp(-($ms-530)/130)*[math]::Cos(($ms-530)/97)}
 }else{
  $u=[math]::Min(1.0,[math]::Max(0.0,($ms-155)/565.0))
  $p=1-$u*$u*(3-2*$u)
  $dip=if($ms -lt 320){18*[math]::Pow([math]::Sin($ms*[math]::PI/320),2)}else{-7*[math]::Pow([math]::Sin(($ms-320)*[math]::PI/610),2)}
 }
 if($ms -lt 940){Set-FrogPostureFrame $p $dip;return}
 $postureTimer.Stop()
 $script:sitting=!$script:sitting
 Set-FrogPostureFrame ([double]$script:sitting) 0
 $seatItem.Header=if($script:sitting){'起身'}else{'坐下'}
 $script:busyUntil=0
 $direction=$script:walkAfter
 $script:walkAfter=0
 $pending=$script:pendingTouch
 $script:pendingTouch=''
 if($pending -and !$script:dragging -and !$menu.IsOpen){Request-FrogTouch $pending $script:pendingX;return}
 if($direction -and !$script:dragging -and !$touch.IsMouseCaptured -and !$menu.IsOpen){Start-FrogWalk $direction}
}
$postureTimer.Add_Tick({Update-FrogPosture})





