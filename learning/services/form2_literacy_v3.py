"""Private version 3 specification. Existing state-machine protocol retained.
Dynamic desktop operations require a separate engine; this module is a rubric blueprint only.
"""
HARDWARE = ('monitor','system_unit','keyboard','mouse','motherboard','cpu','ram','ssd','hdd','psu','fan','printer','usb_drive','hdmi','ethernet')
TERMS = ('input','output','processing','storage','hardware','software','operating_system','file','folder','application')
TEXT = 'First Tech Academy Practical Examination'

def grade(state):
    """Grade trusted server-replayed state only, never a client snapshot."""
    h=state.get('hardware',{}); t=state.get('terms',{}); i=state.get('installation',{}); f=state.get('files',{}); o=state.get('organization',{})
    # 15 identifications normalized to 20, rounded down.
    scores=[sum(h.get(str(n))==v for n,v in enumerate(HARDWARE))*20//len(HARDWARE),
        sum(4 for k in ('ram','ssd','power','peripherals','boot') if i.get(k) is True),
        sum(4 for ok in (f.get('typed')==TEXT,f.get('text_saved')==TEXT,f.get('pdf_saved')==TEXT,f.get('captured') is True,f.get('screenshot_saved') is True) if ok),
        sum(4 for k in ('classified','folder_created','renamed','moved','copied_and_opened') if o.get(k) is True),
        sum(2 for n,v in enumerate(TERMS) if t.get(str(n))==v)]
    return sum(scores),scores
