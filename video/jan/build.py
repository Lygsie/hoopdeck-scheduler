"""Builds the January 2027 specs. Run from video/: python3 jan/build.py
Then stamp follow lines and series numbers with follow_plan.stamp(spec, post_id), or they are lost."""
import json,os
T1,RW,LW,RC,LC=[7.5,8.9],[13.1,6.3],[1.9,6.3],[14.5,1.0],[0.5,1.0]
O5={"1":T1,"2":RW,"3":LW,"4":LC,"5":[10.4,2.6]}; D5={"1":[7.5,7.6],"2":[12.0,5.6],"3":[3.0,5.6],"4":[1.9,1.9],"5":[9.0,2.0]}
def ar(a,b,k='cut',l=None):
    x={"from":a,"to":b,"type":k}
    if l: x["label"]=l
    return x
def sc(text,acc='',body='',sec=2.6,**k):
    d={"text":text,"accent":acc.split(),"seconds":sec}
    if body: d["body"]=body
    d.update(k); return d
def card(text,acc,body,sec=2.9): return sc(text,acc,body,sec,court=False)
def fight(text,acc,*m):
    at=[0.15,1.7,3.4,4.8][:len(m)]
    return sc(text,acc,'',at[-1]+2.0,court=False,chat=[{'who':'Assistant coach','text':t,'at':at[i],'me':i%2==1} for i,t in enumerate(m)])
FREE=lambda l,q:{"line1":l,"accent":["free"],"line2":"hoopdeck.app","question":q}
PRO=lambda q:{"line1":"Try Pro free for 7 days","accent":["free"],"line2":"hoopdeck.app/upgrade","sub":"Cancel anytime. A$6 a month after that.","question":q}
V={}
TAG="\n\n#juniorbasketball #basketballcoach #youthbasketball #basketballaustralia #hoopdeck"
def v(day,slug,title,hook,acc,scenes,cta,cover,cap,extra=''):
    V[day]=dict(slug=slug,title=title,cap=cap+TAG+extra,app=False,spec={"hook":hook,"accent":acc.split(),"meme":True,"music_seed":day,"scenes":scenes,"cta":cta,"cover":cover})
def app(day,slug,title,hook,acc,bub,scenes,cta,cover,cap,extra=''):
    h={"text":hook,"accent":acc.split(),"seconds":2.6}
    if bub: h["bubbles"]=[{"sender":bub[0],"msg":bub[1]}]
    V[day]=dict(slug=slug,title=title,cap=cap+TAG+extra,app=True,spec={"music_seed":day,"hook":h,"scenes":scenes,"cta":cta,"cover":cover})
def cov(bg,k,t,a,**x): return dict(bg=bg,kicker=k,title=t,accent=a.split(),**x)
STAT=" #basketballstats"; IQ=" #basketballiq"
UP="\n\nTry Pro free for 7 days, cancel anytime 👉 hoopdeck.app/upgrade (link in bio)"; FR="\n\n{} free 👉 hoopdeck.app (link in bio)"

v(2,'equal-minutes-final','Debate: equal minutes in a grand final','U12 grand final. Equal minutes or best five?','final. five?',[
 sc('Tied. Two minutes left.','Tied.','Your best five, or whoever is next?',1.6,offense=O5,defense=D5,ball="1"),
 fight('Two coaches. One bench.','One','We played fair all season. We don\'t stop now.','Everyone got minutes to GET here. It\'s a final.','So the kids on the bench can just watch?'),
 card('Decide in round 1','1','Tell the parents before the season, not in the final. Send this to your team manager.')],
 FREE('Plan your minutes free','Grand final: equal minutes or best five?'),cov('red','Coaches debate','Equal minutes in a final?','final?',court_at=3.2,tag='A or B?',court_box=[0,1,15,10.5]),
 "U12 grand final. Tied. Two minutes left. Equal minutes or your best five? 🏆\n\nWhatever you pick, tell the parents in round 1, not on the day.\n\nSend this to your team manager 👀 Side A or side B? 👇"+FR.format('Plan your minutes'))
v(3,'mvp-a-or-b','Stats: who is your MVP, A or B?','Only one gets MVP. A or B?','MVP. A B?',[
 sc('Lock it in','in','',3.2,court=False,timer=3,versus={"a":[["POINTS",18],["REBOUNDS",2],["ASSISTS",1],["STEALS",1]],"b":[["POINTS",8],["REBOUNDS",9],["ASSISTS",6],["STEALS",2]]}),
 sc('B. 30 to 23.5','B.','That\'s the MVP score in HoopDeck. Rebounds, assists and steals all count.',3.6,court=False,versus={"a":[["POINTS",18],["REBOUNDS",2],["ASSISTS",1],["STEALS",1]],"b":[["POINTS",8],["REBOUNDS",9],["ASSISTS",6],["STEALS",2]],"win":"b"}),
 card('Points are the loud stat','loud','The other three win you games.',2.2)],
 PRO('Did you pick A or B?'),cov('wood','You decide','Who is your MVP?','MVP?',image='vs-3.png',tag='A or B?'),
 "Only one of them gets MVP. A or B? 🏆\n\nA: 18 points, 2 rebounds, 1 assist, 1 steal\nB: 8 points, 9 rebounds, 6 assists, 2 steals\n\nComment before the answer 👇 No changing it."+UP,STAT)
app(5,'who-scored-what','Pro: who actually scored what?','Final buzzer. Who actually scored what?','Who',("Team group chat","How many did Tom get??"),[
 {"img":"live_select.png","taps":[[0.3,160,183],[1.1,330,327]],"cam":[[415,330,720],[415,330,680]],"text":"Tap a player. Tap a stat.","accent":["Tap"],"seconds":2.4},
 {"img":"live_final.jpg","cam":[[415,338,720],[415,561,720]],"boxes":[[1.5,9,84,586,746,890,"green"]],"text":"The box score is already done","accent":["already","done"],"body":"Points, rebounds, assists, steals, blocks.","seconds":3.0},
 {"card":True,"text":"No more guessing.","accent":["guessing."],"seconds":1.6}],PRO('Who keeps the stats for your team?'),
 cov('white','Game day','Who scored what?','what?',image='live_final.jpg',image_crop=[70,0,780,450]),
 "Final buzzer. The group chat wants numbers. You've got a scoreline and a guess. 📊\n\nTap the player, tap the stat, and the box score is done before you've packed up.\n\nWho keeps the stats for your team? 👇"+UP,STAT)
x3=[10.9,4.2]
v(6,'2-second-challenge-post','Challenge: 2 seconds, who is open?',"Somebody's wide open. You've got 2 seconds.",'open. 2',[
 sc("Who's open?",'open?','The ball is with player 5.',2.4,timer=2,offense=O5,defense={**D5,"3":x3},ball="5"),
 sc("3. All alone.",'3.','Two defenders on the ball means someone is free.',2.4,highlight="3"),
 sc("Skip it across",'Skip','Teach your big: feel the double, look far side.',2.6,ball="3",arrows=[ar([10.4,2.6],LW,'pass')])],
 FREE('Draw your own plays free','Did you get it in 2 seconds?'),cov('white','2-second challenge',"Who's open?",'open?',court_at=3.0,tag='2s',court_box=[0,0,15,10]),
 "Somebody's wide open. You've got 2 seconds ⏱️🏀\n\nComment the number before the reveal 👇\n\nTwo defenders on the ball always means someone's free. Send this to a player who needs to see the floor 👀"+FR.format('Draw your own plays'),IQ)
v(7,'box-out','Box out: stop watching the shot','Shot goes up. Your whole team just watches.','watches.',[
 sc('Three watchers','Three','Everyone is looking at the ball.',1.4,offense={"1":[3.9,5.2],"2":[7.5,7.4],"3":[11.1,5.2]},defense={"1":[5.6,3.2],"2":[7.5,4.6],"3":[9.4,3.2]},ball="2"),
 sc("The offence doesn't watch","doesn't",'Two free runs to the ring.',2.6,ball=None,offense={"1":[6.0,1.6],"3":[9.0,1.6]},arrows=[ar([3.9,5.2],[6.0,1.6]),ar([11.1,5.2],[9.0,1.6])]),
 sc('Fixed: hit, turn, hold','Fixed:','Find a body first. Then find the ball.',3.0,offense={"1":[4.2,4.6],"2":[7.5,6.8],"3":[10.8,4.6]},defense={"1":[5.2,3.7],"2":[7.5,5.4],"3":[9.8,3.7]}),
 card('Three stops, then swap','Three','Coach shoots, 3-on-3. Defence needs three rebounds in a row.',2.6)],
 FREE('Draw your drills free','Does your team box out or ball-watch?'),cov('red','Rebounding','Stop watching the shot','watching',court_at=3.4,court_box=[1.5,0,13.5,8.5],tag='3v3'),
 "Shot goes up. Everyone watches it. Then you wonder where the rebounds went 🏀\n\nHit, turn, hold. Find a body, then the ball.\n\nDrill: coach shoots, 3-on-3, three stops in a row to swap.\n\nDoes your team box out or ball-watch? 👇"+FR.format('Draw your drills'))
app(8,'40-minutes-vs-10','Free: 40 minutes for Jake, 10 for Max','40 minutes for Jake. 10 for Max.','40 10',("Max's Mum","Is Max ok? He barely played"),[
 {"img":"rot_before.jpg","cam":[[415,430,720],[415,440,690]],"boxes":[[0.4,9,690,320,748,575,"red"]],"text":"Nobody planned it. It just happens.","accent":["just","happens."],"seconds":2.8},
 {"img":"rot_after.jpg","cam":[[415,440,690],[415,430,720]],"boxes":[[0.4,9,690,320,748,575,"green"]],"text":"Same 7 kids. Fair minutes.","accent":["Fair"],"body":"30 or 25 each. Always 5 on court.","seconds":3.0},
 {"img":"rot_after.jpg","cam":[[320,630,560],[310,640,540]],"boxes":[[0.4,9,86,730,545,812,"green"]],"text":"And your subs, by the minute","accent":["subs,"],"seconds":2.4}],
 FREE('Plan fair minutes free','Do you plan your subs, or wing it?'),cov('dark','Fair minutes','40 minutes vs 10','10',image='rot_before.jpg',image_crop=[80,262,752,612]),
 "40 minutes for Jake. 10 for Max. Nobody meant it. Nobody planned it either. 😬\n\nPlan it before tip-off and you've got an answer for every parent.\n\nDo you plan your subs or wing it? 👇"+FR.format('Rotation Planner:'))
v(9,'4-fouls-debate','Debate: 4 fouls in the 3rd, sit them?','Best player. 4 fouls. 3rd quarter. Sit them?','4 Sit',[
 sc('One more and they\'re gone','gone','You\'re up by 3.',1.6,offense=O5,defense=D5,ball="2"),
 fight('The bench is split','split','Sit them. We need them for the last five.','Those minutes are gone too. Leave them on.','And when they foul out?'),
 sc('Or hide them','hide','Swap them onto the quietest scorer. No reaching.',2.8,highlight="X4",defense={"4":[1.9,1.9]})],
 PRO('4 fouls in the 3rd: sit or play?'),cov('wood','Coaches debate','4 fouls. Sit them?','Sit',court_at=3.2,tag='A or B?',court_box=[0,1,15,10.5]),
 "Best player. 4 fouls. 3rd quarter. You're up by 3. Do you sit them? 🤔\n\nA: save them for the end\nB: leave them on\n\nSend this to your assistant and see if you agree 👀"+UP)
v(10,'subbed-all-five','Subbed all five, lost the lead','Subbed all five. There goes the lead.','five. lead.',[
 sc('Up by 10, all in rhythm','10,','',1.4,offense=O5,ball="1"),
 sc('Five cold players','cold','Nobody has found their matchup. Nobody has touched the ball.',2.8,remove=["1","2","3","4","5"],offense={"6":T1,"7":RW,"8":LW,"9":LC,"10":[10.4,2.6]},ball="6"),
 sc('Two in, three stay','Two','Someone on court always knows what is going on.',3.0,remove=["8","9","10"],offense={"3":LW,"4":LC,"5":[10.4,2.6]}),
 card('Sub in pairs','pairs','Next two sit beside you a minute early, watching their matchup.',2.6)],
 FREE('Plan your subs free','Sub in pairs or all five?'),cov('red','Subs','Never sub all five','five',court_at=6.0,court_box=[0,0,15,10],tag='5 out'),
 "Up by 10. Subbed all five. There goes the lead 😩\n\nSub in pairs. Three stay on, two come in, and someone always knows what's going on.\n\nSend this to the coach who does line changes 🏒 Pairs or all five? 👇"+FR.format('Plan your subs'))
FX={"1":[8.9,7.3],"2":[12.0,5.6],"3":[5.4,4.6],"4":[5.0,2.2],"5":[10.9,3.9]}
v(11,'one-pass-who-moved','One pass: how many defenders moved?','One pass. How many of your defenders moved?','How many',[
 sc('Watch the defence','defence','',1.2,offense=O5,defense=D5,ball="1"),
 sc('Zero. They watched it.','Zero.','X3 and X4 are guarding nobody useful.',2.6,ball="2",arrows=[ar(T1,RW,'pass')],highlight="X3",highlight_color="red"),
 sc('Fixed: everyone moves','Fixed:','Pressure the ball. Far side drops into the key.',3.2,defense=FX,highlight="X3"),
 card('Move while it\'s in the air','air','Shell drill, 4-on-4. If a defender is late, start again.',2.6)],
 FREE('Draw your defence free','How many of yours move?'),cov('dark','Team defence','One pass. Who moved?','moved?',court_at=5.6,court_box=[0,0,15,10],tag='0/5'),
 "One pass. How many of your defenders moved? 👀\n\nIf the answer is one, that's why the far side is always open.\n\nMove while the ball is in the air, not after it's caught. Run it in a 4-on-4 shell drill.\n\nHow many of yours move? 👇"+FR.format('Draw your defence'),IQ)
app(12,'nobody-claps-for','Pro: the kid nobody claps for','The kid nobody claps for has 7 rebounds a game','7 rebounds',("From the stands","who's number 7 again?"),[
 {"img":"parent_view.png","cam":[[235,620,470],[235,610,440]],"boxes":[[0.4,9,12,568,470,602,"green"]],"text":"7 rebounds. 2 steals. 3 blocks.","accent":["7","2","3"],"body":"And 8 points nobody mentioned.","seconds":3.0},
 {"img":"card_def_2x.png","cam":[[349,436,960],[349,436,880]],"text":"Give them their moment","accent":["moment"],"body":"A card to save and share.","seconds":2.8,"chime":True,"enter":True},
 {"card":True,"text":"Stats see what the crowd misses.","accent":["misses."],"seconds":2.2}],PRO('Who is that kid on your team?'),
 cov('red','Every team has one','The kid nobody claps for','nobody',image='card_def_2x.png',tilt=3),
 "Every team has one. No highlights. No claps. 7 rebounds, 2 steals and 3 blocks a game 🛡️\n\nCount it, then tell them. It changes how a kid sees themselves.\n\nTag them, or tell us their number 👇"+UP,STAT)
v(13,'broken-offence','Challenge: spot what is broken','This offence is broken. Spot it in 3 seconds.','broken. 3',[
 sc("What's wrong here?",'wrong','Look left.',3.2,timer=3,offense={**O5,"4":[2.6,5.0]},defense={**D5,"3":[3.7,6.3],"4":[5.6,2.8]},ball="1"),
 sc('3 and 4. Same spot.','Same','One defender is guarding both of them.',2.6,highlight="4",highlight_color="red"),
 sc('Fixed: go to the corner','Fixed:','Now it takes two defenders.',2.8,offense={"4":LC},defense={"3":[3.0,5.6],"4":[1.9,1.9]},arrows=[ar([2.6,5.0],LC)],highlight="4")],
 FREE('Draw your spacing free','Did you spot it?'),cov('wood','3-second challenge',"What's broken here?",'broken',court_at=3.2,tag='3s',court_box=[0,0,15,10]),
 "This offence is broken. You've got 3 seconds to spot it ⏱️🏀\n\nComment what's wrong before the reveal 👇\n\nTwo attackers in one spot means one defender guards both. Send this to the kid who follows the ball 😅"+FR.format('Draw your spacing'),IQ)
v(14,'zone-in-u10s','Debate: zone in U10s','Zone defence in U10s. Smart or lazy?','Smart lazy?',[
 sc('Five kids in the key','key','',1.6,offense={"1":T1,"2":RW,"3":LW,"4":LC,"5":RC},defense={"1":[5.4,6.4],"2":[9.6,6.4],"3":[3.2,3.4],"4":[7.5,3.2],"5":[11.8,3.4]},ball="1"),
 fight('Smart or lazy?','lazy?','It stops their one fast kid. We win.','They\'re U10s. They can\'t shoot over it yet.','Not my problem, is it?'),
 card('Check your rules first','rules','Some junior comps don\'t allow it. Send this to your assistant coach.',2.6)],
 FREE('Draw your defence free','Zone in U10s: smart or lazy?'),cov('red','Coaches debate','Zone in U10s?','Zone',court_at=3.2,tag='A or B?',court_box=[0,0,15,10]),
 "Zone in U10s. Smart or lazy? 🔥\n\nA: it works, we win\nB: nobody learns to guard a player\n\nCheck your comp's rules first, some don't allow it. Then fight it out in the comments 👇"+FR.format('Draw your defence'))
app(15,'nobody-knows-the-play','Free: nobody knows the play','"Run the play!" Nobody knows the play.','Nobody',("Your point guard","which one is that again"),[
 {"img":"plays.jpg","cam":[[415,430,720],[562,425,400]],"boxes":[[1.0,9,424,246,748,606,"green"]],"text":"Show them. Don't shout it.","accent":["Show"],"body":"Example plays, ready to open.","seconds":2.8},
 {"img":"board.jpg","taps":[[0.4,451,502],[1.2,601,585]],"cam":[[415,500,740],[415,520,660]],"text":"Or draw your own","accent":["own"],"body":"Drag the players. Draw the lines.","seconds":2.8},
 {"card":True,"text":"One play they know beats ten they don't.","accent":["One"],"seconds":2.4}],
 FREE('Draw your plays free','How many plays does your team really know?'),cov('white','Coach board','Nobody knows the play','Nobody',image='plays.jpg',image_crop=[424,246,750,606]),
 "\"Run the play!\" ...which one is that again? 😅\n\nOne play they know beats ten they don't. Show it on a screen, walk it, then run it.\n\nHow many plays does your team really know? Be honest 👇"+FR.format('Draw your plays'))
SA=[["POINTS",12],["SHOTS","5/18"],["HIT RATE","28%"]]; SB=[["POINTS",8],["SHOTS","4/6"],["HIT RATE","67%"]]
v(16,'last-shot-a-or-b','Stats: who takes the last shot?','Last shot. Who takes it, A or B?','Last A B?',[
 sc('Lock it in','in','',3.2,court=False,timer=3,versus={"a":SA[:2],"b":SB[:2]}),
 sc('B. 67% beats 28%','B.','A scored more. A also missed 13.',3.2,court=False,versus={"a":SA,"b":SB,"win":"b"}),
 card('Points hide the misses','misses','Track makes and misses, not just the score.',2.2)],
 PRO('A or B for the last shot?'),cov('dark','You decide','Who takes the last shot?','last',image='vs-16.png',tag='A or B?'),
 "One shot left. Who takes it? 🎯\n\nA: 12 points on 5/18\nB: 8 points on 4/6\n\nComment A or B before the answer 👇 Then send it to the kid who says they're \"feeling it\" 😅"+UP,STAT)
B4={"1":T1,"2":RW,"3":LW,"4":LC}
v(17,'baseline-drive','Baseline drive: who helps?','Baseline drive. Nobody helps. Layup.','Nobody',[
 sc('Beaten on the wing','Beaten','',1.2,offense=B4,defense={"1":[7.5,7.6],"2":[12.0,5.6],"3":[3.0,5.6],"4":[1.9,1.9]},ball="2"),
 sc('X4 never moved','X4','Glued to a kid in the far corner.',2.6,offense={"2":[9.4,1.8]},defense={"2":[10.9,3.0]},arrows=[ar(RW,[9.4,1.8],'dribble')],highlight="X4",highlight_color="red"),
 sc('Fixed: X4 meets the drive','Fixed:','Step across early. X3 drops to cover the corner.',3.2,offense={"2":[11.6,2.0]},defense={"2":[12.5,3.6],"4":[9.9,1.8],"3":[3.4,2.8]},highlight="X4",arrows=[ar([3.0,5.6],[3.4,2.8])]),
 card('Shout "help!"','"help!"','If they can\'t hear you, you didn\'t help.',2.2)],
 FREE('Draw your defence free','Who helps on your team?'),cov('wood','Help defence','Baseline drive. Who helps?','helps?',court_at=5.8,court_box=[0,0,15,9.5]),
 "Baseline drive. Nobody helps. Layup. Again 😤\n\nThe far-side defender has to leave their player and meet the ball outside the key. The next one drops to cover.\n\nLoud \"help!\" every time. Who helps on your team? 👇"+FR.format('Draw your defence'),IQ)
O={"1":T1,"2":RW,"3":LW,"4":RC,"5":LC}
v(18,'pass-then-stand','They pass, then stand there','They pass. Then they just stand there.','stand',[
 sc('Pass and watch','watch','',1.2,offense=O,ball="1"),
 sc('Pass, then cut','cut','Hard to the ring, hands ready.',2.8,ball="2",offense={"1":[7.5,3.4]},arrows=[ar(T1,RW,'pass'),ar(T1,[7.5,3.4])]),
 sc('Everyone fills the gap','fills','Cutter to the corner. The next two move up a spot.',3.2,offense={"1":LC,"5":LW,"3":T1},arrows=[ar([7.5,3.4],LC),ar(LC,LW),ar(LW,T1)]),
 card('Same shape. New cutter.','New','Swing it back and go again. Five passes before you shoot.',2.6)],
 FREE('Draw your offence free','Does your team cut or stand?'),cov('red','Team offence','Pass. Then move.','move.',court_at=5.4,court_box=[0,0,15,10],tag='5-out'),
 "They pass. Then they stand there and admire it 🧍\n\nPass, cut, fill. The cutter goes to the corner and the next two move up.\n\nRule at training: five passes before anyone shoots.\n\nCut or stand: which one's your team? 👇"+FR.format('Draw your offence'))
app(19,'the-dad-who-counts','Pro: the dad who counts every point','That dad who counts every point? Give him a job.','job.',("Tom's Dad","I had him on 14, not 12"),[
 {"img":"keeper_link.png","cam":[[415,571,700],[415,590,660]],"boxes":[[0.4,9,145,752,686,899,"green"]],"text":"Send him one link","accent":["one"],"body":"No login needed.","seconds":2.6},
 {"img":"live_select.png","taps":[[0.3,160,183],[1.1,330,327]],"cam":[[415,330,720],[415,330,680]],"text":"He taps. You coach.","accent":["You"],"seconds":2.6},
 {"img":"live_final.jpg","cam":[[415,338,720],[415,561,720]],"text":"Everyone's happy","accent":["happy"],"body":"Live score and a full box score.","seconds":2.4}],PRO('Who is that parent on your team?'),
 cov('wood','Every team has one','The dad who counts every point','every',image='live_final.jpg',image_crop=[70,0,780,450]),
 "\"I had him on 14, not 12.\" Every team has one 😂\n\nDon't argue with him. Hire him. Send one link and he keeps the stats while you coach.\n\nTag that parent 👇"+UP,STAT)
v(20,'trapped','Challenge: trapped, who is safe?',"You're trapped. Who's the safe pass?",'trapped. safe',[
 sc('A, B or C?','A, B C?','',3.2,timer=3,offense={"1":[1.8,9.6],"2":[7.8,10.0],"3":LC,"4":RW,"5":[5.8,6.4]},defense={"1":[2.6,11.0],"2":[1.1,8.3],"3":[6.3,9.9],"4":[1.8,2.0],"5":[8.6,3.8]},ball="1",arrows=[ar([1.8,9.6],[7.8,10.0],'pass','A'),{**ar([1.8,9.6],[5.8,6.4],'pass','B'),'label_off':-52},ar([1.8,9.6],LC,'pass','C')]),
 sc('B. The middle.','B.','A and C both go straight past a defender.',2.6,highlight="5"),
 sc('Flash to the ball','Flash','Trap comes? Nearest big runs to the middle, hands up.',2.8,ball="5",arrows=[ar([1.8,9.6],[5.8,6.4],'pass')])],
 FREE('Draw your press break free','A, B or C?'),cov('white','3-second challenge',"You're trapped. Now what?",'trapped.',court_at=3.6,tag='A B C',court_box=[0,1,11,12]),
 "You're trapped on the sideline. A, B or C? ⏱️🏀\n\nComment your pass before the reveal 👇\n\nWhen the trap comes, someone has to flash to the middle. Send this to your point guard 👀"+FR.format('Draw your press break'),IQ)
v(21,'skips-training','Debate: skips training, starts Saturday?','Skipped training all week. Starts on Saturday?','Skipped Starts',[
 sc("They're your best player",'best','',1.6,offense=O5,defense=D5,ball="1",highlight="1"),
 fight('Friday night, 9pm','9pm','Start them. Kids don\'t drive themselves to training.','The other nine turned up. What do I tell them?','Tell them we want to win?'),
 card('One rule for everyone','One','Even your best player. Send this to your team manager.',2.6)],
 FREE('Plan your starting five free','Miss training: start or bench?'),cov('dark','Coaches debate','Skips training. Still starts?','starts?',court_at=3.3,tag='A or B?',court_box=[0,1,15,10.5]),
 "Skipped training all week. Best player on the team. Do they start Saturday? 😬\n\nA: start them, they're a kid\nB: training earns the start\n\nSend this to your team manager before it comes up 👀 A or B? 👇"+FR.format('Plan your starting five'))
app(22,'no-sub-plan','Free: tip-off in 10, no sub plan','Tip-off in 10 minutes. No sub plan?','10 No',("Assistant coach","who's on after 5 mins?"),[
 {"img":"rot_after.jpg","taps":[[0.4,323,336],[0.9,323,373],[1.4,323,410]],"cam":[[415,430,720],[415,430,640]],"text":"Tap who's on in each block","accent":["Tap"],"seconds":2.6},
 {"img":"rot_after.jpg","cam":[[415,540,720],[415,560,690]],"boxes":[[0.4,9,82,578,748,656,"green"]],"text":"It checks you've got 5","accent":["5"],"body":"Every block, every time.","seconds":2.4},
 {"img":"rot_after.jpg","cam":[[320,630,560],[310,640,540]],"text":"Read it out on the bench","accent":["bench"],"body":"Who's in, who's out, and when.","seconds":2.6}],
 FREE('Make your sub plan free','When do you plan your subs?'),cov('red','Game day','No sub plan? 10 minutes.','10',image='rot_after.jpg',image_crop=[80,262,752,612]),
 "Tip-off in 10 minutes. Your assistant asks who's on next. You say \"we'll see\" 😅\n\nTap who's on in each block. It checks you've always got 5 and writes the subs out for you.\n\nWhen do you plan yours: night before, car park or never? 👇"+FR.format('Rotation Planner:'))
v(23,'down-1-5-seconds','Challenge: down 1, 5 seconds left','Down 1. 5 seconds. Who gets the ball?','1. 5',[
 sc('A or B?','A B?','Sideline ball.',3.2,timer=3,offense={"1":[14.5,8.6],"2":[10.0,11.0],"3":LW,"4":LC,"5":[10.4,3.2]},defense={"1":[13.0,8.4],"2":[8.6,10.4],"3":[3.0,5.6],"4":[1.9,1.9],"5":[11.2,4.5]},ball="1",arrows=[{**ar([14.5,8.6],[10.0,11.0],'pass','A'),'label_off':-52},ar([14.5,8.6],[10.4,3.2],'pass','B')]),
 sc('A. Get it in first.','A.','B looks better, but X5 is standing in the lane.',2.8,highlight="X5",highlight_color="red"),
 sc('5 seconds is plenty','plenty','Catch, turn, attack the ring.',2.8,ball="2",arrows=[ar([14.5,8.6],[10.0,11.0],'pass')])],
 FREE('Draw your last play free','A or B?'),cov('red','Last play','Down 1. 5 seconds.','5',court_at=3.6,tag='A or B?',court_box=[4,1,15,12.5]),
 "Down 1. 5 seconds. Sideline ball. A or B? ⏱️\n\nComment before the reveal 👇\n\nYou can't score if you never get it in. Safe catch, then attack. Does your team have a play for this? 👀"+FR.format('Draw your last play'),IQ)
XA=[["POINTS",10],["REBOUNDS",1],["ASSISTS",0],["STEALS",0]]; XB=[["POINTS",10],["REBOUNDS",6],["ASSISTS",4],["STEALS",3]]
v(24,'both-scored-10','Stats: both scored 10','Both scored 10. Only one had a big game.','10. one',[
 sc('Same points. Look again.','again.','',2.6,court=False,versus={"a":XA,"b":XB}),
 sc('B: 13 extra plays. A: 1.','13','Rebounds, assists and steals never make the group chat.',3.2,court=False,versus={"a":XA,"b":XB,"win":"b"}),
 card('What do you praise?','praise?','Kids repeat what gets noticed.',2.2)],
 PRO('What stat do you praise most?'),cov('white','Same points','Both scored 10','10',image='vs-24.png',tag='A or B?'),
 "Both scored 10. The group chat says they had the same game. They didn't 👀\n\nA: 10 points, 1 rebound\nB: 10 points, 6 rebounds, 4 assists, 3 steals\n\nKids repeat what gets noticed. What stat do you praise most? 👇"+UP,STAT)
v(25,'transition-defence','You miss, they score: get back','You miss. They get a layup. Every time.','Every',[
 sc('Everyone chased the rebound','chased','',1.2,offense={"1":[4.6,12.4],"2":[11.8,12.4]},defense={"1":[7.4,12.6],"2":[9.2,11.4],"3":[9.6,13.2]},ball="1"),
 sc('First back: the ring','ring','Run to the key, then turn around.',2.6,offense={"1":[4.8,10.4],"2":[12.4,9.4]},defense={"1":[7.5,3.4]},arrows=[ar([7.4,12.6],[7.5,3.4])]),
 sc('Second back: stop the ball','ball','Slow it down. No reaching.',2.6,defense={"2":[5.6,8.8]},arrows=[ar([9.2,11.4],[5.6,8.8])],highlight="X2"),
 sc('Third: find a player','player','Now it is 3 against 2.',2.6,defense={"3":[11.2,7.4]},arrows=[ar([9.6,13.2],[11.2,7.4])])],
 FREE('Draw your drills free','Who is first back on your team?'),cov('dark','Get back','Ring. Ball. Player.','Ball.',court_at=8.6,court_box=[2,1.5,15,13],tag='1 2 3'),
 "You miss. They get a layup. Every single time 😤\n\nFirst back: protect the ring\nSecond back: stop the ball\nThird: find a player\n\nSay it out loud at training until they do. Who's always first back on your team? 👇"+FR.format('Draw your drills'))
app(26,'same-question-12-times','Pro: same question, 12 parents','12 parents. Same question. Every week.','12 Same',("Parents group chat","What was the score? Who do we play next?"),[
 {"img":"parent_view.png","cam":[[250,170,500],[235,330,470]],"text":"Pin one link in the chat","accent":["one"],"body":"No app. No login for families.","seconds":2.8},
 {"img":"parent_view.png","cam":[[235,560,470],[235,620,450]],"boxes":[[0.4,9,10,500,474,800,"green"]],"text":"They look it up. You don't.","accent":["You"],"body":"You choose what families can see.","seconds":2.8},
 {"card":True,"text":"Your phone goes quiet.","accent":["quiet."],"seconds":1.8}],PRO('What does your group chat ask most?'),
 cov('wood','Group chat','12 parents. Same question.','Same',image='parent_view.png',image_crop=[0,0,482,360]),
 "\"What was the score?\" x12 📱\n\nPin one link in the chat and let families look it up. You choose what they see.\n\nWhat does your group chat ask the most? 👇"+UP)
v(27,'asleep-on-defence','Challenge: who is asleep on defence?','One defender is asleep. 3 seconds. Find them.','asleep. 3',[
 sc("Who's asleep?",'asleep?','The ball is in the corner.',3.2,timer=3,offense={"1":T1,"2":RW,"3":LW,"4":LC,"5":[4.7,2.4]},defense={"1":[6.0,6.8],"2":[12.0,5.6],"3":[3.0,5.0],"4":[1.9,1.6],"5":[4.4,3.8]},ball="4"),
 sc('X2. Miles from the ball.','X2.','Guarding someone who can\'t get a pass.',2.6,highlight="X2",highlight_color="red"),
 sc('Fixed: get to the key','Fixed:','Two passes away means help. See the ball and your player.',3.0,defense={"2":[8.2,3.4]},highlight="X2",arrows=[ar([12.0,5.6],[8.2,3.4])])],
 FREE('Draw your defence free','Did you find them?'),cov('red','3-second challenge',"Who's asleep?",'asleep?',court_at=3.2,tag='3s',court_box=[0,0,15,10]),
 "One defender is asleep 😴 You've got 3 seconds.\n\nComment the number before the reveal 👇\n\nTwo passes away means you're the help. Send this to the kid who guards the far wing 👀"+FR.format('Draw your defence'),IQ)
v(28,'u10s-shooting-threes','Debate: U10s shooting threes','U10s launching threes. Let them?','threes. Let',[
 sc('From way out here','way','',1.6,offense={"1":T1,"2":RW,"3":LW},defense={"1":[7.5,7.0],"2":[11.8,5.4],"3":[3.2,5.4]},ball="1"),
 fight('Let them or not?','not?','Confidence first. Let them shoot.','That\'s a throw, not a shot. The habit sticks.','Nobody got better by not shooting.'),
 card('Or try this','this','Good form up close first. Same form? One step back.',2.6)],
 FREE('Draw your drills free','U10s shooting threes: yes or no?'),cov('wood','Coaches debate','U10s shooting threes?','threes?',court_at=3.2,tag='A or B?',court_box=[0,0,15,10]),
 "U10s launching threes. Let them, or move them in? 🎯\n\nA: confidence first\nB: bad habits stick\n\nWe'd go close range first, then one step back when the form holds. You? 👇\n\nSend this to a coach who'd disagree 👀"+FR.format('Draw your drills'))
app(29,'up-20-won-by-6','Pro: up 20, won by 6','Up by 20. Won by 6. What happened?','20. 6.',("Assistant coach","how did that get so close??"),[
 {"img":"live_mid.jpg","cam":[[415,338,720],[415,325,690]],"boxes":[[0.4,9,82,62,748,210,"green"]],"text":"28-8. Cruising.","accent":["28-8."],"seconds":2.4},
 {"img":"live_final.jpg","cam":[[415,325,690],[415,338,720]],"boxes":[[0.4,9,82,62,748,210,"red"]],"text":"32-26. Lucky.","accent":["32-26."],"body":"That's an 18-4 run against you.","seconds":2.8},
 {"img":"live_final.jpg","cam":[[415,561,720],[415,570,690]],"boxes":[[0.4,9,415,590,748,628,"green"]],"text":"Go back and find out why","accent":["why"],"body":"Every basket is in the play-by-play.","seconds":2.6}],PRO('Biggest lead you have ever blown?'),
 cov('dark','What happened?','Up 20. Won by 6.','6.',image='live_final.jpg',image_crop=[70,40,760,240]),
 "Up 28-8. Cruising. Final score 32-26 😳\n\nThat's an 18-4 run against you. Was it the subs? The press? The play-by-play tells you.\n\nBiggest lead you've ever blown? 👇"+UP,STAT)
v(30,'good-shot-bad-shot','Challenge: good shot or bad shot?','Good shot or bad shot? Two rounds.','Good bad',[
 sc('Round 1: player 2 shoots','1:','',2.3,timer=2,offense=O5,defense={**D5,"2":[9.8,5.0],"5":[9.0,2.0]},ball="2"),
 sc('Good shot','Good','Feet set. Nearest defender miles away.',2.0,highlight="2"),
 sc('Round 2: player 1 shoots','2:','',2.3,timer=2,offense={"1":[7.5,4.6]},defense={"1":[7.5,3.2],"3":[6.0,5.0],"2":[9.0,5.0]},ball="1"),
 sc('Bad shot','Bad','Three defenders on one player.',2.0,highlight="1",highlight_color="red"),
 sc('Two teammates wide open','open','Stop, pivot, kick it out.',2.6,ball="2",arrows=[ar([7.5,4.6],RW,'pass')],highlight="2")],
 FREE('Draw your offence free','Did you get both?'),cov('white','2 rounds','Good shot or bad shot?','bad',court_at=3.2,tag='2s',court_box=[0,0,15,10]),
 "Good shot or bad shot? Two rounds, 2 seconds each ⏱️🏀\n\nComment your answers before the reveal 👇\n\nShow your team this before training, then ask them the same question every time someone shoots 👀"+FR.format('Draw your offence'),IQ)
v(31,'first-training-back','First training back: your 60 minutes','First training back. Your 60 minutes, sorted.','60 sorted.',[
 sc('No plan? Take this one.','Take','',1.4,offense={"1":[11.8,10.4],"2":[3.2,10.4],"3":[12.6,11.8],"4":[2.4,11.8]},ball="1"),
 sc('Split it like this','this','',4.2,court=False,stats={"title":"60 minutes","rows":[["Warm-up game",8],["Skill 1",10],["Skill 2",12],["Compete",12],["Game",14],["Wrap-up",4]]}),
 sc('Or print one, done for you','print','',3.2,court=False,page={"image":"app/free-layups-page.png","tilt":-3})],
 {"line1":"Free 60-minute session","accent":["free"],"line2":"hoopdeck.app/shop","sub":"One page. Print it tonight.","question":"What's your first drill back?"},
 cov('red','First training back','60 minutes, sorted','sorted',image='free-layups-page.png',image_crop=[0,0,1323,1000],tag='60 min'),
 "First training back and no plan? Here's your 60 minutes 📋\n\n8 warm-up game\n10 skill 1\n12 skill 2\n12 compete\n14 game\n4 wrap-up\n\nOr print a full layups session, free 👉 hoopdeck.app/shop (or link in bio, then tap Shop)\n\nWhat's your first drill back? 👇",' #basketballdrills')

for day,x in V.items():
    x['spec']['cover']['accent']=[a for a in x['spec']['cover']['accent']]
    path=('app/' if x['app'] else 'specs/')+f"jan{day:02d}-{x['slug']}.json"; x['path']=path
    if not x['app']:
        c=x['spec']['cover']
        if c.get('image'): c['image']='../app/'+c['image']
    json.dump(x['spec'],open(path,'w'),indent=1,ensure_ascii=False)
json.dump({d:{k:x[k] for k in('slug','title','cap','app','path')} for d,x in V.items()},open('jan/posts.json','w'),indent=1,ensure_ascii=False)
print(len(V),sorted(set(range(2,32))-set(V)))
