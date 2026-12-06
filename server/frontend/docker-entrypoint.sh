#!/bin/sh
# Enables TLS (see tls.conf.template) only if cert files are actually mounted in -
# local dev has none, so it keeps running plain :3000 exactly as before.
set -e

if [ -f /etc/nginx/tls/fullchain.pem ] && [ -f /etc/nginx/tls/privkey.pem ]; then
    echo "TLS cert found - enabling :443"
    cp /etc/nginx/tls.conf.template /etc/nginx/conf.d/tls.conf
else
    echo "No TLS cert mounted at /etc/nginx/tls - serving plain :3000 only"
fi

exec nginx -g 'daemon off;'
