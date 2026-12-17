#!/bin/sh
set -eu

die() { echo "$1" >&2; exit 1; }
fqdn() {
    printf '%s\n' "$1" | LC_ALL=C grep -Eq '^([a-zA-Z0-9]([a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?\.)+[a-zA-Z]{2,63}$'
}
ipv4() { printf '%s\n' "$1" | LC_ALL=C grep -Eq '^([0-9]{1,3}\.){3}[0-9]{1,3}$'; }
sender() {
    case "$1" in
        *@*) [ "${1##*@}" = "$POSTFIX_DOMAIN" ] || return 1 ;;
        *) return 1 ;;
    esac
    printf '%s\n' "${1%@*}" | LC_ALL=C grep -Eq '^[a-zA-Z0-9][a-zA-Z0-9._+-]{0,63}$'
}
for value in "$POSTFIX_HOSTNAME" "$POSTFIX_DOMAIN"; do
    fqdn "$value" || die 'Nom de domaine SMTP invalide.'
done
case "$POSTFIX_HOSTNAME" in
    *."$POSTFIX_DOMAIN") ;;
    *) die 'Le nom SMTP doit être un sous-domaine du domaine expéditeur.' ;;
esac
sender "$POSTFIX_FROM" && sender "$POSTFIX_ENVELOPE_FROM" || die 'Les deux adresses SMTP doivent appartenir au domaine expéditeur.'
submission="${POSTFIX_SUBMISSION:-local}"
port=25
case "$submission" in
    local)
        ipv4 "$POSTFIX_SUBMISSION_IP" && ipv4 "$POSTFIX_API_IP" || die 'Adresse privée SMTP invalide.'
        listener="$POSTFIX_SUBMISSION_IP:$port"
        interfaces="$POSTFIX_SUBMISSION_IP"
        trusted="$POSTFIX_API_IP/32"
        relay='permit_mynetworks, reject'
        client="$relay"
        internal="$POSTFIX_API_IP"
        macro=''
        ;;
    mtls)
        listener=587
        interfaces=all
        trusted=''
        client=''
        relay='permit_tls_clientcerts, reject'
        internal='127.0.0.1'
        macro='MacroList daemon_name=ORIGINATING'
        ;;
    *) die 'Mode de soumission SMTP inconnu.' ;;
esac
printf '%s\n' "$POSTFIX_DKIM_SELECTOR" | LC_ALL=C grep -Eq '^[a-zA-Z0-9][a-zA-Z0-9-]{0,62}$' || die 'Sélecteur DKIM invalide.'

mode="${POSTFIX_DELIVERY:-direct}"
case "$mode" in
    direct)
        case "$POSTFIX_DOMAIN" in
            *.test|*.invalid|*.example|*.localhost|example.com|example.net|example.org)
                die 'Un domaine expéditeur réel est requis en mode direct.' ;;
        esac
        defer='' ;;
    hold) defer='smtp' ;;
    *) die 'Mode SMTP inconnu.' ;;
esac

for name in tls.crt tls.key dkim.key; do
    [ -s "/run/postfix-secrets/$name" ] || die 'Certificat ou clé SMTP/DKIM manquant.'
done
openssl pkey -in /run/postfix-secrets/dkim.key -check -noout >/dev/null 2>&1 || die 'Clé DKIM illisible.'
openssl x509 -in /run/postfix-secrets/tls.crt -noout -checkend 0 >/dev/null 2>&1 || die 'Certificat TLS illisible ou expiré.'
install -d -m 0750 -o opendkim -g opendkim /run/telco-dkim
install -m 0400 -o opendkim -g opendkim /run/postfix-secrets/dkim.key /run/telco-dkim/signing.key
printf '%s\n' "$internal" > /run/telco-dkim/internal
install -d -m 0750 /etc/postfix/tls
install -m 0644 /run/postfix-secrets/tls.crt /etc/postfix/tls/server.crt
install -m 0600 /run/postfix-secrets/tls.key /etc/postfix/tls/server.key

cat > /etc/opendkim.conf <<CONF
Syslog no
LogWhy no
Mode s
Canonicalization relaxed/relaxed
Domain $POSTFIX_DOMAIN
Selector $POSTFIX_DKIM_SELECTOR
KeyFile /run/telco-dkim/signing.key
InternalHosts /run/telco-dkim/internal
Socket inet:8891@127.0.0.1
UserID opendkim
PidFile /run/telco-dkim/opendkim.pid
OversignHeaders From
$macro
CONF

printf '%s OK\n' "$POSTFIX_ENVELOPE_FROM" > /etc/postfix/telco-senders
map_type="$(postconf -h default_database_type)"
postmap "$map_type:/etc/postfix/telco-senders"
# Install only a submission listener on the dedicated Docker network.
postconf -M# smtp/inet
postconf -M "$listener/inet=$listener inet n - n - 12 smtpd"
postconf -M 'postlog/unix-dgram=postlog unix-dgram n - n - 1 postlogd'
postconf -e \
    "myhostname = $POSTFIX_HOSTNAME" "mydomain = $POSTFIX_DOMAIN" \
    "inet_interfaces = $interfaces" 'inet_protocols = ipv4' \
    "mynetworks = $trusted" \
    'mydestination =' 'relay_domains =' 'relayhost =' 'smtp_fallback_relay =' \
    "defer_transports = $defer" \
    'maillog_file = /dev/stdout' 'smtpd_tls_security_level = encrypt' \
    'smtpd_tls_cert_file = /etc/postfix/tls/server.crt' \
    'smtpd_tls_key_file = /etc/postfix/tls/server.key' \
    'smtpd_tls_mandatory_protocols = >=TLSv1.2' \
    'smtp_tls_security_level = encrypt' 'smtp_tls_mandatory_protocols = >=TLSv1.2' \
    'smtp_bind_address = 0.0.0.0' 'smtp_host_lookup = dns' \
    'smtpd_sasl_auth_enable = no' 'disable_vrfy_command = yes' \
    'smtpd_delay_reject = no' "smtpd_client_restrictions = $client" \
    "smtpd_relay_restrictions = $relay" \
    "smtpd_sender_restrictions = check_sender_access $map_type:/etc/postfix/telco-senders, reject" \
    'smtpd_recipient_limit = 1' 'message_size_limit = 262144' \
    'smtpd_milters = inet:127.0.0.1:8891' 'milter_default_action = tempfail' \
    'milter_protocol = 6' 'bounce_size_limit = 1' \
    'maximal_queue_lifetime = 8m' 'bounce_queue_lifetime = 8m' \
    'queue_run_delay = 60s' 'minimal_backoff_time = 60s' 'maximal_backoff_time = 120s'
if [ "$submission" = mtls ]; then
    secrets=/run/postfix-secrets
    openssl verify -purpose sslclient -CAfile "$secrets/client-ca.crt" "$secrets/client.crt" >/dev/null ||
        die 'Certificat client SMTP invalide.'
    install -m 0644 "$secrets/client-ca.crt" /etc/postfix/tls/client-ca.crt
    fingerprint="$(openssl x509 -in "$secrets/client.crt" -noout -sha256 -fingerprint | cut -d= -f2)"
    [ -n "$fingerprint" ] || die 'Empreinte client SMTP manquante.'
    printf '%s OK\n' "$fingerprint" > /etc/postfix/telco-clients
    postmap "$map_type:/etc/postfix/telco-clients"
    postconf -e 'smtpd_tls_ask_ccert = yes' 'smtpd_tls_req_ccert = yes' \
        'smtpd_tls_CAfile = /etc/postfix/tls/client-ca.crt' 'smtpd_tls_fingerprint_digest = sha256' \
        "relay_clientcerts = $map_type:/etc/postfix/telco-clients" \
        'milter_macro_daemon_name = ORIGINATING'
fi

postfix check
opendkim -x /etc/opendkim.conf
exec postfix start-fg
