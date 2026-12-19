#!/usr/bin/env bash
# Deploy fix/settings-create-config-cta to main. Run only when told.
set -euo pipefail
cd /tmp/cx2
BRANCH=fix/settings-create-config-cta
KEY=/tmp/cx2-deploy-key
[ -f "$KEY" ] || ssh-keygen -t ed25519 -f "$KEY" -N "" -C "chatify-deploy-$(date +%Y%m%d%H%M)" >/dev/null
echo "PUBKEY: $(cat "$KEY.pub")"
export GIT_SSH_COMMAND="ssh -i $KEY -o IdentitiesOnly=yes -o StrictHostKeyChecking=accept-new -o BatchMode=yes"
for i in $(seq 1 40); do
  if timeout 15 git ls-remote git@github.com:Harsh23Kashyap/Chatify.git HEAD >/dev/null 2>&1; then echo "KEY AUTHORIZED"; break; fi
  sleep 3
done
git fetch -q git@github.com:Harsh23Kashyap/Chatify.git main:refs/remotes/deploymain
git checkout -q "$BRANCH"
git checkout -q -B deploy-tmp refs/remotes/deploymain
git merge --no-ff -q "$BRANCH" -m "Merge $BRANCH: Create a new configuration button and Build with AI naming"
git push git@github.com:Harsh23Kashyap/Chatify.git HEAD:main
git log --oneline -2
echo "PUSHED; wait for Render rebuild, then verify /chatify/settings.html shows the Create a new configuration button"
