/* Policy IDs are part of the authenticated checkpoint format. */
static int web_port(int id)
{
    switch(id){
    case 'L': case 'W': return 80;
    case 'l': case 'w': return 81;
    default: return 0;
    }
}

static int same_lan(uint32_t a,uint32_t station,uint32_t router)
{
    return !((a^station)>>8) && a!=router && (a&255) && (a&255)!=255;
}
