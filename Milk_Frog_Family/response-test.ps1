$timer.Stop()
$follow.IsChecked=$false
$script:tapCount=0
Request-FrogTouch 'pat' 290
Wait-FrogSample 175
Request-FrogTouch 'pat' 290
Wait-FrogSample 325
if(!$responseTimer.IsEnabled -or !$script:snuggle -or $rig.Positions[17].X -ge 365){throw 'Nuzzle direction'}
Save-SeatFrame 'nuzzle'
Wait-FrogSample 1450
if($tiltPose.IsVisible -or $responseTimer.IsEnabled){throw 'Nuzzle reset'}
Start-FrogPosture $true
Wait-FrogSample 1050
Request-FrogTouch 'tickle' 280
Wait-FrogSample 155
Request-FrogTouch 'tickle' 280
Wait-FrogSample 145
Request-FrogTouch 'tickle' 280
Wait-FrogSample 240
if(!$responseTimer.IsEnabled -or $script:snuggle -or $rig.Positions[17].X -le 391 -or $protest.Opacity -lt .8){throw 'Dodge direction'}
Save-SeatFrame 'protest'
$script:holding=$true
$script:down=[Windows.Point]::new(379,200)
$script:pressPoint=[Windows.Point]::new(300,160)
$script:pressedAt=$clock.ElapsedMilliseconds-400
Start-FrogCarry
if($responseTimer.IsEnabled -or !$script:dragging -or $protest.Opacity -gt 0){throw 'Response to carry'}
Stop-FrogHold
Wait-FrogSample 500
Start-FrogPosture $false
Wait-FrogSample 1030
if($script:sitting -or $script:busyUntil -gt $clock.ElapsedMilliseconds){throw 'Stand after response'}
'Repeated touch checks passed'
foreach($x in 310,315,308,318,445){Update-FrogStroke $x 150}
if($responseTimer.IsEnabled){throw 'One-way pass triggered a stroke'}
Update-FrogStroke 350 154
if(!$responseTimer.IsEnabled -or !$script:snuggle){throw 'Return stroke missed'}
Stop-FrogResponse
'Stroke checks passed'
