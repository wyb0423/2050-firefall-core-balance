"""Evaluate the subset of AI triggers and values exercised by the offline checks."""
from pdx_script import entries, mapping


def condition(block, state):
    result = []
    for key, op, value in entries(block):
        if key in ('OR', 'AND'):
            children = [condition([k, o, v], state) for k, o, v in entries(value)]
            result.append(any(children) if key == 'OR' else all(children))
        elif key == 'NOR':
            result.append(not any(condition([k, o, v], state) for k, o, v in entries(value)))
        elif key in ('any_scope_state', 'any_neighbouring_state'):
            result.append(any(condition(value, s) for s in state[key]))
        elif key == 'NOT':
            result.append(not condition(value, state))
        elif key == 'scope:target_country':
            assert op == '?='
            target = state.get(key)
            result.append(target is not None and condition(value, target))
        elif key == 'exists' and value == 'scope:target_country':
            if state.get(value) is None:
                return False
            result.append(True)
        elif key == 'has_attitude':
            assert mapping(value) == {'who': 'scope:target_country', 'attitude': 'antagonistic'}
            result.append(state['scope:target_country']['antagonistic'])
        elif key == 'has_strategic_adjacency':
            result.append(state[value]['adjacent'])
        elif key == 'scope:target_country.country_rank':
            assert (op, value) == ('<=', 'root.country_rank')
            result.append(state['scope:target_country']['rank'] <= state['rank'])
        elif key in ('owner', 'scope:target_state'):
            result.append(condition(value, state[key]))
        elif key in ('is_country_type', 'is_homeland_of_country_cultures', 'always', 'is_subject_of', 'has_claim_by'):
            result.append(state.get(key, 'yes' if key == 'always' else None) == value)
        elif key == 'ig:ig_industrialists':
            result.append(state['industrialists'])
        elif key == 'exists':
            assert value == 'ig:ig_industrialists'
            result.append(state['industrialists'])
        elif key in ('has_game_rule', 'has_strategy', 'has_law_or_variant', 'has_modifier', 'has_variable', 'has_law'):
            result.append(value in state[key])
        elif key == 'institution_investment_level':
            institution, check = entries(value)
            assert institution[:2] == ('institution', '=') and check[:2] == ('value', '>=')
            result.append(state[institution[2]] >= int(check[2]))
        elif key == 'bureaucracy' and op == '<=':
            result.append(state[key] <= float(value))
        elif key in ('is_ai', 'approaching_bureaucracy_shortage'):
            result.append(state[key] == value)
        else:
            assert op == '>=', (key, op)
            result.append(state[key] >= float(value))
    return all(result)


def calc(block, state):
    result, matched = 0, False
    for key, op, value in entries(block):
        if key == 'desc':
            continue
        if key == 'if':
            matched = condition(mapping(value)['limit'], state)
            if matched:
                result = calc(['value', '=', str(result)] + value[3:], state)
        elif key == 'else':
            if not matched:
                result = calc(['value', '=', str(result)] + value, state)
        else:
            assert op == '=', (key, op)
            v = calc(value, state) if isinstance(value, list) else state[value] if value in state else float(value)
            if key == 'value': result = v
            elif key == 'add': result += v
            elif key == 'subtract': result -= v
            elif key == 'multiply': result *= v
            elif key == 'divide': result /= v
            elif key == 'min': result = max(result, v)
            elif key == 'max': result = min(result, v)
            else: raise AssertionError(key)
    return result
