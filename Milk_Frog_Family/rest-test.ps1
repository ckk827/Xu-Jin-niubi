if($script:busyUntil -gt $clock.ElapsedMilliseconds){
 if(Update-FrogRest){throw "Rest interrupted pat"}
 Wait-FrogSample 950
}
# Drive idle deadlines directly instead of waiting for the random intervals.
function Finish-TestPosture {
 if(!$postureTimer.IsEnabled){throw 'Missing stance transition'}
 $script:postureStart-=1000
 Update-FrogPosture
}
$script:nextNap=0
$script:holding=$true
if(Update-FrogRest){throw 'Rest interrupted mouse hold'}
$script:holding=$false
if(!(Update-FrogRest)){throw 'Missed idle sit'}
Finish-TestPosture
if(!$script:sitting -or !$script:autoSeated){throw 'Automatic seat failed'}
$script:nextNap=0
[void](Update-FrogRest)
if(!$script:napping){throw 'Seated nap failed'}
Reset-FrogRest
$script:standAt=0
[void](Update-FrogRest)
Finish-TestPosture
if($script:sitting -or $script:autoSeated){throw 'Automatic rise failed'}
Start-FrogPosture $true
Finish-TestPosture
$script:standAt=0
if(Update-FrogRest){throw 'Manual seat overridden'}
Start-FrogPosture $false
Finish-TestPosture
$autoRest.IsChecked=$false
$script:nextNap=0
[void](Update-FrogRest)
if(!$script:napping -or $postureTimer.IsEnabled){throw 'Standing nap fallback failed'}
Reset-FrogRest
$autoRest.IsChecked=$true
Wait-FrogSample 550
'Rest checks passed'

