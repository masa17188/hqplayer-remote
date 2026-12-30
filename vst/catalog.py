"""All effects of the Tone Lab: where they come from, their pictures, the knobs shown first and the recommended settings."""
import glob,os,re
import boot
from vinyl import Vinyl
from evening import Evening
from care import Care
from voice import Voice
H=os.path.dirname(os.path.abspath(__file__)); V=os.environ.get('HQPR_VST3') or r'C:\Program Files\Common Files\VST3'
STATIONS=('tube','tape','fun','fix','night')   # 'night' = the way out: levelling comes after all colour, so that tubes still follow the full dynamics
class F(str): pat=''
def find(pat): f=F(_find(pat)); f.pat=pat; return f
def _find(pat):
    for root in (os.path.join(H,'plugins'),V):
        for f in sorted(glob.glob(os.path.join(glob.escape(root),pat))+glob.glob(os.path.join(glob.escape(root),'*',pat))):
            if os.path.isdir(f): f=next(iter(glob.glob(os.path.join(glob.escape(f),'Contents','x86_64-win','*.vst3'))),f)
            return f
    return os.path.join(V,pat)
STEPS=(1,2,3,4,6,8,10,15)
CH2=r'^(drive|bias|lpfreq|ogain|mode|drymix)[2-8]'
CATALOG={
 'care':dict(st='fix',n=['修正','Correction'],by='HQP Remote',pic='eq',d=['去刺耳、低音收紧、人声结像、微动态、空气感、低音泛音','De-harsh, tight bass, spotlight, quiet detail, air, bass overtones'],native=Care,nomatch=1,knobs=['harsh','what','bass','where'],
   presets=[(['柔和小提琴','Soft violin'],dict(raw=[1/3,0.,0.,0.])),(['修饰老录音','Old record'],dict(raw=[1/3,2/3,1/3,.5]))]),
 'evening':dict(st='night',nomatch=1,n=['夜间聆听','Night listening'],by='HQP Remote',pic='comp',d=['轻的抬高，响的压低，音色不变','Lifts what is soft, holds back what is loud, same tone'],native=Evening,knobs=['even','middle','lift','hold'],
   presets=[(['轻','Light'],dict(raw=(.33/.75,14/22,.3,5/14))),(['中','Medium'],dict(raw=(.5/.75,11/22,.5,8/14))),(['重','Strong'],dict(raw=(1.,9/22,.8,12/14)))]),
 'voice':dict(st='tube',n=['纯净胆味','Pure tube'],by='HQP Remote',pic='ppamp',d=['给人声、乐器或全部音乐补温暖的泛音，还能把峰值压圆','Warm overtones for a voice, an instrument or any music; can also round the peaks'],native=Voice,knobs=['amount','body','third','press','follow','tail','pol','who','kind'],sw=('who',),opt=dict(pol=[['−',0],['对齐 In step',.5],['＋',1]]),spy=1,pure=1,start=2,
   presets=[([f'{a} · {p} %',f'{c} · {p} %'],dict(raw=[k,w,p/12])) for k,w,a,c in ((0,0,'女声','Female'),(0,1,'男声','Male'),(.05,0,'小提琴','Violin'),(.1,0,'大提琴','Cello'),(.15,0,'拨弦','Plucked'),(.2,0,'钢琴','Piano'),(.25,0,'爵士','Jazz'),(.3,0,'全部音乐','All music')) for p in (1,2,3,4,5,6,7,8,10,12)]),
 'chow':dict(st='tape',own=1,n=['开盘机','Reel recorder'],by='CHOW Tape',pic='sony',d=['按真实开盘机的磁带和磁头计算','Physical model of the tape and heads of a real machine'],file=find('CHOWTapeModel*.vst3'),hide='render|mix_group|output_gain|mid_side|stereo_|oversampling_mode',noshow='^chew|^degrade|^dry_wet|^input_gain|^input_cut_makeup|^tape_on|^loss_on|^azimuth|^tape_mode|^oversampling|_variance|_drift',programs=1,autolag=1,spy=1,quiet=('flutter_depth','wow_depth'),
   lim=dict(tape_drive=(.4,1.),tape_saturation=(.4,1.),tape_bias=(.36,1.),tape_speed=(.1,1.),flutter_depth=(0.,.5),wow_depth=(0.,.5),wow_variance=(0.,.3),wow_drift=(0.,.3),wow_rate=(0.,.3),flutter_rate=(0.,.3)),knobs=['tape_drive','tape_saturation','tape_bias','tape_speed','flutter_depth','wow_depth','flutter_rate','wow_rate','wow_variance','wow_drift'],
   presets=[(['母带 30 英寸','30 ips master'],'30ips Glue'),(['扎实','Solid'],'Solid Tape II'),(['索尼 TC-260','Sony TC-260'],'TC-260'),(['温暖','Warm'],'Warm Tape'),(['卡带味','Cassette'],'Cassette Like')]),
 'vinyl':dict(st='fun',n=['黑胶','Vinyl'],by='HQP Remote',pic='stylus',d=['按唱针和沟槽的几何计算，泛音长在两侧','Calculated from stylus and groove; the overtones grow at the sides'],native=Vinyl,nomatch=1,spy=1,start=1,knobs=['tip','place','groove','centre','warm','tone'],
   opt=dict(tip=[['圆锥 Conical',0],['椭圆 Elliptical',.5],['精细 Fine line',1]],place=[['外圈 Outer',0],['中段 Middle',.5],['内圈 Inner',1]],centre=[['只在两侧 Sides only',0],['真实唱针 Real stylus',1]]),
   presets=[(['现代唱头','Modern'],dict(raw=(1,0,.25,0,2/12,.5))),(['经典唱机','Classic'],dict(raw=(.5,.5,.5,0,4/12,.5))),(['暖厚老唱头','Old and warm'],dict(raw=(0,.5,.375,0,.5,.5))),(['真实内圈','Real inner groove'],dict(raw=(0,1,.25,1,0,.5))),(['只要暖光','Glow only'],dict(raw=(.5,.5,0,0,8/12,0)))]),
}
# recommended combinations: station -> (effect, preset number or strength in %)
COMBOS=[(['小提琴更柔','Softer violin'],dict(fix=('care',0),tube=('voice',22))),(['爵士人声','Jazz vocals'],dict(tube=('voice',73),tape=('chow',3))),(['老录音修饰','Old recordings'],dict(fix=('care',1),tape=('chow',2))),
 (['黑胶之夜','Vinyl evening'],dict(tube=('voice',72),fun=('vinyl',1))),(['深夜细听','Late night'],dict(tube=('voice',72),night=('evening',1))),(['开盘母带','Master tape'],dict(tape=('chow',0)))]
for _k,_v in CATALOG.items(): _v['id']=_k
W={'threshold':'门槛','ratio':'力度','attack':'启动','release':'恢复','gain':'增益','freq':'频率','frequency':'频率','q':'宽窄 Q','type':'类型','dyn':'动态','active':'启用','split':'只压这一段','drive':'驱动','bias':'偏压','mix':'混合','dry':'原声','wet':'效果','quality':'精度','order':'陡度','status':'开关','target':'动态增益','knee':'软硬','depth':'深浅','rate':'快慢','speed':'带速','saturation':'饱和','compression':'压缩','amount':'程度','variance':'变化','tone':'音色','bass':'低音','treble':'高音','thickness':'带厚','spacing':'带距','azimuth':'磁头角度','drift':'漂移'}
FULL={'makeup_db':'整体抬高','soft_knee_db':'柔和度','peak_crest_db':'峰值余量','release_rms_ms':'恢复','release_peak_ms':'峰值恢复','attack_ms':'启动','threshold_db':'门槛','sc_hp_freq_hz':'低音不参与','sc_hp_slope':'低音陡度','sc_stereo_diff':'声道独立','dry_mix_db':'原声混合','dry_wet':'混合','dry_mix':'原声混合','dry_mix_mode':'混合方式','compress':'压缩','timing':'速度','triode':'单端量','clas_ab':'甲乙类','clas_b':'乙类','input':'输入','tube':'胆味','asymmetry':'不对称','freqresponse':'冷暖','crosstalklevel':'声道串音','relaxed':'放松响应','drive_db':'驱动','lpfreq_hz':'高音上限','drymix':'原声混合','mode':'电路','input_drive_db':'推动','col':'音色','sat_lim':'饱和/限幅','trafo':'变压器','shape':'饱和形状','tilt':'倾斜','flutter':'抖晃','flutspd':'抖晃快慢','headbmp':'磁头低音','headfrq':'低音位置','output':'输出','dynamics':'动态','recovery':'恢复','limiter':'限幅','color':'音色','wf':'抖晃','hr':'HR','mid_hip':'中间低切','sidehip':'两侧低切','h_limit':'高音限制','gv_wear':'唱针磨损','rate':'采样率','rez':'位深','tape_drive':'驱动','tape_saturation':'饱和','tape_bias':'偏磁','tape_speed':'带速','tape_mode':'算法','playhead_gap':'磁头缝隙','flutter_depth':'抖晃','wow_depth':'慢抖','wide_band_gain_db':'增益','output_gain_db':'输出增益','freq_response':'冷暖','filter_structure_filter_structure':'滤波方式','lookahead_lookahead':'预读','auto_gain_auto_gain':'自动增益','gain_scale_gain_scale':'总力度','output_gain_output_gain':'输出增益','chew_freq':'次数','input_cut_makeup':'补回被切部分','tone_transition_frequency':'分界频率','degrade_point1x':'细微档','input_filters_on_off':'两头滤波','input_low_cut':'低切','input_high_cut':'高切'}
FULL.update({'full_range':'全频段','drive_db':FULL.get('drive_db','驱动'),'low_cut':'切低音','high_cut':'切高音','eqonoff':'胆味均衡','inputgain':'驱动','hr':'动态保留','warmth':'温暖','trafo':'变压器','scoop_gain':'中频凹陷','scoop_freq':'凹陷频率','eqposition':'均衡位置','mid':'中音'})
IV={'drive':['浓淡','Amount'],'asymmetry':['通透','Transparency'],'freqresponse':['厚亮','Body']}
VO={'kind':['类型','Kind'],'who':['男声（关 = 女声）','Male voice (off = female)'],'amount':['浓淡','Amount'],'body':['厚亮','Body'],'third':['力度','Force'],'follow':['强弱跟随','Follow'],'tail':['余韵','Tail'],'pol':['泛音怎么加','How the overtones are added'],'press':['峰值压圆','Rounded peaks']}
VN={'tip':['唱针','Stylus'],'place':['唱片位置','Place on the record'],'groove':['沟槽味','Groove'],'centre':['加在哪里','Where it is added'],'warm':['两侧暖泛音','Warm sides'],'tone':['唱头音色','Cartridge tone']}
GR={'compress':'压限','tone':'音调','vibrato':'抖晃','rate':'抖晃快慢','mix':'原声混合'}
def label(i,k,name):
    if i=='ivgi' and k in IV: return IV[k]   # named after what they really do (measured 2026-12-26)
    if i=='voice': return VO[k]
    if i=='vinyl': return VN[k]
    if i=='gramo': z=GR[k]
    elif k in FULL: z=FULL[k]
    else:
        q=re.sub(r'^(band_\d|hp|lp|wide_band|input|compression|loss|wow|flutter|degrade|chew|tone|tape)_','',k) if i in ('nova','chow') else re.sub(r'\d+','',k); q=q[:len(q)//2] if i=='zl' and q[:len(q)//2]==q[len(q)//2+1:] else q
        z='开关' if q=='on_off' else ' '.join(dict.fromkeys(W.get(t,'') for t in q.split('_') if W.get(t))) or name
        if i=='zl': z={'filter_status':'开关','filter_type':'类型','order':'陡度','lrmode':'声道','freq':'频率','gain':'增益','target_gain':'动态增益','q':'宽窄 Q','dynamic_on':'动态','dynamic_bypass':'暂停动态','dynamic_relative':'相对门槛','threshold_db_':'门槛','threshold_db':'门槛','knee_width':'柔和度','attack':'启动','release':'恢复','dynamic_rms_length':'平均时间','dynamic_rms_mix':'平均比例','dynamic_smooth':'平滑','side_filter_type':'检测类型','side_order':'检测陡度','side_freq':'检测频率','side_q':'检测 Q'}.get(re.sub(r'_+$','',q),z)
    return [z,re.sub(r'\s+',' ',str(name)).strip()]
def group(i,k):
    if i=='nova':
        m=re.match(r'band_(\d)',k)
        return ['低频','中低','中高','高频'][int(m[1])-1] if m else {'hp':'低切','lp':'高切','wi':'整体压缩'}.get(k[:2],'整机')
    if i=='zl':
        m=re.search(r'(?<!\d)([1-8])(?!\d)',k); return f'第 {m[1]} 段' if m else '整机'
    if i=='chow':
        for a,b in (('input','输入'),('tone','音色'),('compression','压缩'),('loss','磁头'),('tape_spa','磁头'),('tape_thi','磁头'),('tape_spe','磁头'),('playhead','磁头'),('azimuth','磁头'),('tape','磁带'),('wow','抖晃'),('flutter','抖晃'),('degrade','老化'),('chew','卷带')):
            if k.startswith(a): return b
        return '整机'
    return '全部'
