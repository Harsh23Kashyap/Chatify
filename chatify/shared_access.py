"""Fail-closed access boundary for shared built-in gallery apps.

Not an authentication system. Imported, visitor-owned children and standalone apps
keep their existing authorization. Unknown shared-app API routes are denied.

A visitor session may build its own app: drafts, build jobs, reviews, downloads
and the launch of a separate workspace are allowed because every one of them is
keyed by the caller's visitor owner. Editing the shared app - its configuration,
keys, prompts, theme, versions or exports - stays denied, so the boundary here
never authorizes a write to shared state.
"""
PUBLIC_READS = frozenset(('/api/config','/api/theme','/api/health','/api/guide-seen','/api/actions'))
VISITOR_READS = frozenset(('/api/scopes','/api/chats','/api/turns','/api/export-all','/api/profile','/api/similar','/api/ratings','/api/stats','/api/export','/api/uploads','/api/topics','/api/topic-turns','/api/bibtex','/api/answer-markdown','/api/pdf'))
VISITOR_POSTS = frozenset(('/api/chats','/api/profile','/api/rate','/api/import','/api/ask','/api/ask-stream','/api/regenerate','/api/branch','/api/rename','/api/pin','/api/delete','/api/restore','/api/delete-turn','/api/restore-turn','/api/uploads','/api/upload-file','/api/upload-pdf','/api/load-url','/api/delete-upload','/api/remove-upload','/api/rename-topic','/api/suggestions','/api/actions/prepare','/api/actions/execute'))
# Building a visitor's own configuration. Reads expose the shared app's model
# choice (never its key) and the caller's own drafts and workspaces.
BUILD_READS = frozenset(('/api/settings','/api/settings/build/drafts','/api/settings/build/draft','/api/settings/build/active','/api/settings/build/job','/api/provider/status','/api/nerds'))
# Writes here only touch state keyed by the visitor's owner, or start a workspace
# that only that visitor can open. /api/provider/key, /api/catalog/key,
# /api/websearch/key, /api/codegen/infer and every /api/settings write stay out.
BUILD_POSTS = frozenset(('/api/settings/build/draft','/api/settings/build/talk','/api/settings/build/start','/api/settings/build/refine','/api/settings/build/deploy','/api/settings/build/parse','/api/settings/build/review','/api/settings/build/download','/api/settings/build/save','/api/settings/build/launch','/api/settings/build/cancel','/api/settings/build/retry','/api/settings/build/review-saved-provider','/api/codegen','/api/codegen/draft','/api/codegen/review','/api/codegen/test','/api/codegen/sample','/api/provider/models','/api/provider/test','/api/nerds/stop','/api/nerds/remove'))

# The evidence check on the build page reads the visitor's own launched workspace
# over loopback (source list, preflight, job) with no model calls and no writes to
# the shared app. The gate cannot see which workspace a request names, so it lets
# this one route reach the handler, which refuses any workspace the caller did not
# launch. Every other build write stays listed in BUILD_POSTS.
OWNER_CHECKED_POSTS = frozenset(('/api/settings/build/workspace-check','/api/settings/build/restart','/api/settings/build/take-home'))

def allowed(path, method):
    return ((method == 'GET' and path in PUBLIC_READS | VISITOR_READS | BUILD_READS)
            or (method == 'POST' and path in VISITOR_POSTS | BUILD_POSTS | OWNER_CHECKED_POSTS))

def needs_visitor(path):
    return path not in PUBLIC_READS
