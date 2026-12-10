from types import MethodType

def install_navigation(site):
    if getattr(site, '_fta_grouped', False): return
    original = site.get_app_list
    site.site_header = 'First Tech Academy | AB Tech Bridge'
    site.site_title = 'Institutional administration'
    site.index_title = 'Management centre'
    def grouped(self, request, app_label=None):
        apps = original(request, app_label)
        if app_label: return apps
        groups = {}
        def category(app, name):
            if app == 'academy_finance': return 'Referral partnerships' if 'referral' in name else 'Financial affairs'
            if app == 'learning':
                if any(x in name for x in ('live','classroom','attendance','timetable')): return 'Live classrooms'
                if any(x in name for x in ('payment','invoice','tuition','settlement')): return 'Financial affairs'
                if any(x in name for x in ('certificate','transcript','graduation','document')): return 'Official documents'
                if any(x in name for x in ('teacher','faculty','appointment')): return 'Faculty management'
                if any(x in name for x in ('exam','assessment','submission','grading','attempt')): return 'Examinations'
                if any(x in name for x in ('admission','enrollment','application','student','progression')): return 'Admissions and students'
                if 'professional' in name: return 'Professional education'
                if any(x in name for x in ('academic','curriculum','lesson','subject','module')): return 'Academic affairs'
                return 'Advanced learning records'
            if app in ('auth','authentication','token_blacklist'): return 'Security and accounts'
            return 'Corporate · '+app.replace('_',' ').title()
        for app in apps:
            for model in app['models']:
                title=category(app['app_label'],model['object_name'].lower())
                group=groups.setdefault(title,dict(name=title,app_label='fta_'+str(len(groups)),app_url='',has_module_perms=True,models=[]))
                group['models'].append(model)
        order=['Academic affairs','Professional education','Admissions and students','Faculty management','Live classrooms','Examinations','Official documents','Financial affairs','Referral partnerships','Security and accounts','Advanced learning records']
        return sorted(groups.values(),key=lambda g:(order.index(g['name']) if g['name'] in order else len(order),g['name']))
    site.get_app_list=MethodType(grouped,site)
    site._fta_grouped=True
