"""Display/export limitation, never a semantic verdict or answer-body rewrite."""
UNVERIFIED_NOTE = ('Not independently verified. Citations point to retrieved sources, but do not prove every claim. '
                   'Open a citation to check the passage behind a claim.')

def answer_note(turn):
    # No current path performs independent verification. Legacy missing status,
    # preview and caller-supplied true values cannot establish that it occurred.
    if turn.get('model_status') in ('unreachable', 'invalid_answer', 'cut', 'no_key', 'abstained'):
        return ''  # a failure turn is not an answer to caveat
    if turn.get('response_kind') in ('source_preview', 'question_refused'):
        return ''
    return UNVERIFIED_NOTE if turn.get('evidence') else ''
