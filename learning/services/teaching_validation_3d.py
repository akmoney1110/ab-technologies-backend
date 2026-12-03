from django.core.exceptions import ValidationError

ADVANCED = {'ANIMATION','INTERACTIVE','COMPARISON','EXAMPLE','SUMMARY','KNOWLEDGE_CHECK','MODEL_3D'}

def validate_teaching_configuration(kind, config):
    if kind not in ADVANCED:
        return
    def require(condition, message):
        if not condition:
            raise ValidationError({'configuration': message})
    def string(value):
        return isinstance(value, str) and bool(value.strip()) and len(value) <= 4000
    def items(key):
        rows = config.get(key)
        require(isinstance(rows,list) and 1 <= len(rows) <= 40, f'{key} must contain 1–40 entries.')
        require(all(isinstance(x,dict) and string(x.get('title')) and string(x.get('description')) for x in rows), 'Each entry needs a title and description.')
        return rows
    require(isinstance(config,dict) and config.get('schema_version') == 1, 'Expected configuration schema version 1.')
    if kind == 'ANIMATION':
        require(config.get('template') == 'process_flow', 'Unsupported animation template.')
        items('steps')
        settings = config.get('settings',{})
        require(isinstance(settings,dict), 'Settings must be an object.')
        duration = settings.get('step_duration_ms',2500)
        require(type(duration) is int and 500 <= duration <= 10000, 'Step duration must be 500–10000 ms.')
    elif kind == 'INTERACTIVE':
        require(config.get('template') == 'desktop_explorer', 'Unsupported interactive template.')
        require(all(x.get('icon') in ('monitor','server','keyboard','mouse') for x in items('items')), 'Unsupported desktop component.')
    elif kind == 'KNOWLEDGE_CHECK':
        options = config.get('options')
        require(string(config.get('question')), 'A question is required.')
        require(isinstance(options,list) and 2 <= len(options) <= 10 and all(string(x) for x in options), 'Provide 2–10 text options.')
        index = config.get('correct_index')
        require(type(index) is int and 0 <= index < len(options), 'Invalid correct answer index.')
    elif kind == 'MODEL_3D':
        require(config.get('template') == 'desktop_3d', 'Unsupported 3D template.')
    else:
        items('items')
