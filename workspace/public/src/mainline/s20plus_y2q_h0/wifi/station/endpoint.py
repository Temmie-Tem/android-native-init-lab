"""Adapt the two retained S22+ PCI peers in a *private* output directory."""
from pathlib import Path
import re,subprocess as sp,sys,struct
here=Path(__file__).resolve().parent
d,h,pe,j=map(lambda s:Path(s).resolve(),sys.argv[1:])
o=d/'endpoint'
o.mkdir(exist_ok=True)
old=h/'followup/stock-ready-times/pci'
cold=h/'followup/cold-pci'
# DHD process_nvram_vars, then the padded terminator and count token.
lines=(j/'nvram.txt_CS01_semco_b1').read_bytes().replace(b'\r',b'').splitlines()
v=b''.join(x.partition(b'#')[0]+b'\0' for x in lines if x.partition(b'#')[0])
v+=bytes((-len(v))%4+4)
n=len(v)//4
v+=struct.pack('<HH',n,65535-n)
assert len(v)==9812,len(v)
(o/'frame').write_bytes(v)
for item in ['frames.inc','managed.inc','net.inc']:
 t=(old/item).read_text()
 if item=='net.inc':
    t=t.replace('256','1024').replace('0x40*group','0x100*group')
    t=t.replace('put32(complete+36,rxseq++%253);','seal(complete,40,rxseq++);')
    t=t.replace('put32(done+20,txseq++%253);','seal(done,24,txseq++);')
 (o/item).write_text(t.replace('irq_status|=1;', 'irq_status|=0x10000;'))
s=(h/'followup/chip-discovery/silicon.inc').read_text()
s=s.replace('0x847','0x83e').replace('65,120,72','65,120,48').replace('core>=5','core>=4')
s=s.replace('resets++;', """resets++;
        if(releases){
            puts("MODEL_COLD_RESET");
            memset(ram,0,sizeof(ram));
            memset(regs,0,sizeof(regs));
            releases=bell=remote_read=remote_write=post_read=posted=0;
            front=back=event_read=event_write=submitted=rxhead=rxtail=0;
            accepted=attempts=acks=irq_status=irq_mask=0;
            seq=254;
        }""")
(o/'silicon.inc').write_text(s)
s=(pe/'revision-protocol.inc').read_text().replace('#include "revision-net.inc"','#include "net.inc"')
s=s.replace('window+0x804','shared+0x804')
s=s.replace('0x40*group','0x100*group').replace('irq_status|=1;', 'irq_status|=0x10000;')
s=s.replace('put32(row+20,seq++%253);','''seal(row,24,seq++);
    if(seq==255 && !strcmp(scenario,"bad"))row[20]^=1;
    if(seq==255 && !strcmp(scenario,"late")){
        late_ptr=get64(descriptors+2*16+8);
        memcpy(late_item,row,24);
        row[20]^=1;
    }''')
s=s.replace('static bool completion(','''static uint64_t late_ptr;
static uint8_t late_item[24];
static void seal(uint8_t *row,unsigned len,unsigned epoch){
    row[3]=epoch%253;
    unsigned sum=0;
    for(unsigned i=0;i<len-4;i+=4)sum^=u32le(row+i);
    put32(row+len-4,sum);
}
static bool completion(''')
s=re.sub(r'const uint8_t mac\[6\].*?size=6;', '''static uint8_t mac[6];
            if(cmd==263){if(in!=20 || (body[14]&3)!=2)return false;memcpy(mac,body+14,6);}
            else {memcpy(reply,mac,6);size=6;}''',s)
s=s.replace('8+((12+n+7)&~7U)','20+n')
s=s.replace(' && acks==38','').replace('put16(reply+12,14);put16(reply+14,4);','put16(reply+12,12);put16(reply+14,1);')
s=s.replace('20.82.44','18.41.117').replace('Samsung.G0_US_CN_JP240903','Y2QDCM')
s=s.replace('static uint8_t mac[6];','static uint8_t mac[6];')
s=s.replace('    if(size>slot.len', """    /* DHD output_buf_len is capacity, not the typed value width. */
    if(!strcmp(name,"cur_etheraddr") && cmd==262){
        if((!strcmp(scenario,"retry") && commands==2) || !strcmp(scenario,"reject") ||
           !strcmp(scenario,"offfail"))reply[0]^=4;
    }
    if(cmd==262 && !strcmp(name,"scan_ver") && !strcmp(scenario,"warn"))put16(reply,3);
    if(cmd==262 && !strcmp(name,"wlc_ver") && !strcmp(scenario,"warn"))put16(reply,7);
    if(cmd==262 && !strcmp(name,"country") && !strcmp(scenario,"nonkr"))reply[0]='X';
    if(cmd==262 && !strcmp(name,"clmver") && !strcmp(scenario,"warn"))reply[0]=0;
    if((cmd==262 || cmd==263) && strcmp(scenario,"compact"))size=cap;
    if(cmd==262 && !strcmp(name,"cur_etheraddr") && !strcmp(scenario,"short"))size=5;
    if(size>sizeof(reply))return false;
    if(size>slot.len""").replace('reply[2048]', 'reply[8192]')
s=s.replace('put16(row+12,size);','put16(row+12,cmd==262 && !strcmp(scenario,"oversize") && !strcmp(name,"cur_etheraddr") ? cap+1:size);')
s=s.replace('put16(reply+12,14);put16(reply+14,4);','put16(reply,1);put16(reply+2,16);put16(reply+12,12);put16(reply+14,1);')
s=s.replace('0x4389','0x4375').replace('0x4441','0x4475')
s=s.replace('if(cmd!=263||in<15||!later(1))','if(cmd!=263||in<86||u32le(body+6)!=2||u16le(body+14)!=2||((!scan_count||strcmp(scenario,"negative-clean"))&&(u32le(body+18)||u32le(body+62)!=1))||!later(1))')
s=s.replace('if(rx){irq_status', 'if(rx && strcmp(scenario,"lost")){irq_status')
# Diagnostic records on both data rings exercise validation without
# fabricating a station association or borrowing a real frame.
s=s.replace("    row[0]=10;", """    if(commands==1 && (!strcmp(scenario,"rings") || !strncmp(scenario,"tear",4))){
        for(unsigned i=1;i<=2;i++){
            unsigned len=i==1 ? 24:40;
            uint8_t data[40]={1};
            seal(data,len,254);
            if(!strcmp(scenario,i==1?"teartx":"tearrx"))data[len-1]^=1;
            if(!transfer(c,get64(descriptors+(2+i)*16+8),data,len,true))return false;
            set16(index0+0x200+4*i,1);
        }
    }
    row[0]=10;""")
(o/'revision-protocol.inc').write_text(s)
s=(pe/'peer.c').read_text()
base=re.search(r'Y2Q_CR4_BASE\s+(0x[0-9a-fA-F]+)',(here.parent/'brcmfmac-4375b1.patch').read_text())[1]
s=re.sub('enum . base = .*?;',f'enum {{base={base}, window=4<<20, end=base+1600*1024, shared=base+0x60000}};',s)
s=s.replace('uint8_t ram[end]', 'uint8_t ram[window]')
s=re.sub('enum . info=.*?;', 'enum { info=shared+0x200, descriptors=shared+0x900, index0=shared+0x1000 };',s)
s=re.sub('    set32\\(shared,.*?;', '    set32(shared,0x30040007);set32(shared+80,0x40801001);',s)
s=s.replace('static void publish(void){','static void publish(void){ memset(ram+shared,0,0x2000);')
s=s.replace('window+','shared+').replace('0x40*i','0x100*i').replace('shared+34,100','shared+34,511')
s=s.replace('info+52,2','info+52,40').replace('info+54,4','info+54,43').replace('info+56,3','info+56,5')
s=s.replace('watch_index(c, bank+off, write);','').replace('bank+off+n>end','bank+off+n>window')
s=s.replace('footer[2]={256','footer[2]={128').replace('i<=256','i<=128')
s=s.replace('if(full_image&&full_params&&vector_ok)', 'if(full_image&&full_params&&vector_ok&&footer_ok&&seed_nonzero&&strcmp(scenario,"notready"))')
s=s.replace('off==0xc30','off==0x48').replace('off==0xc34','off==0x4c')
s=s.replace('if(page==sysmem_page && off==0)', '''if(page==common_page+3*4096 && off==4)v=2;
            if(page==common_page+3*4096 && off==0x44)v=99;
            if(page==sysmem_page && off==0)''')
s=re.sub('if\\(page==common_page && off==0\\)v=.*?;', 'if(page==common_page && off==0)v=0x10054375;',s)
s=s.replace('0x4441','0x4475').replace('0x4389','0x4375')
s=s.replace('vfu_pci_set_class(c,2,128,0);','vfu_pci_set_class(c,2,128,0); ((uint8_t*)vfu_pci_get_config_space(c))[8]=5;')
s=re.sub('hostcaps=get32.*?;', 'hostcaps=get32(shared+84)==0x801407;',s)
s=s.replace('fault_init();','').replace('fault_end();','')
s=s[:s.index('        if (next_event)')] + '''        if(late_ptr && cleared){
            static long due;
            if(!due)due=now_ms()+4;
            if(now_ms()<due){ms=1;}else{
            if(!transfer(c,late_ptr,late_item,24,true))errors++;
            late_ptr=0;}
        }
''' +s[s.index('        if(poll(&fd'):]
s=s.replace('window+0x800','shared+0x800').replace('if(!strcmp(scenario,"late"))','if(0)')
s=s.replace('window-13+i','shared-13+i').replace('tx_size()', '24').replace('rx_size()', '40')
(o/'peer.c').write_text(s)
sp.run(['cc','-O2','-g','-I',cold/'vendor-lib/include',o/'peer.c','-o',o/'peer','-L',cold,
        '-Wl,-rpath,'+str(cold),'-lvfio-user'],check=True)
