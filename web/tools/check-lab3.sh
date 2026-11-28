set -u
A=${APP_A:-http://localhost:8001}
B=${APP_B:-http://localhost:8002}
JSON='Content-Type: application/json'
fail=0

sql() { docker compose exec -T postgres psql -q -At -U app -d app -c "$1"; }
token() {
  curl -s -X POST "$A/v1/auth/login" -H "$JSON" -d "{\"login\":\"$1\",\"password\":\"$2\"}" \
    | sed -n 's/.*"access_token":"\([^"]*\)".*/\1/p'
}
key() { echo "Idempotency-Key: check-$(date +%s)-$RANDOM$RANDOM"; }
body() { printf '%s\n' "$LAST" | tail -1; }
field() { body | sed -n "s/.*\"$1\":\"\{0,1\}\([^\",}]*\).*/\1/p"; }
check() { if [ "$2" = "$3" ]; then echo "OK   $1"; else echo "FAIL $1: очікували '$3', отримали '$2'"; fail=1; fi; }

sql "DELETE FROM registration WHERE tournament_id = 't-cs2'; UPDATE tournament SET available = slots WHERE id = 't-cs2'; UPDATE match SET winner_reg_id = NULL, status = 'scheduled', finished_at = NULL, version = 1 WHERE id = 'm-final';" \
  || { echo "не вдалося скинути дані: система запущена?"; exit 1; }

expect() {
  local name=$1 code=$2; shift 2
  LAST=$(curl -s -i "$@" | tr -d '\r')
  local got; got=$(printf '%s\n' "$LAST" | head -1 | awk '{print $2}')
  if [ "$got" = "$code" ]; then echo "OK   $name ($got)"; else echo "FAIL $name: очікували $code, отримали $got"; fail=1; fi
}

echo "--- О3.1 Вхід"
expect "вхід з неправильним паролем"            401 -X POST "$A/v1/auth/login" -H "$JSON" -d '{"login":"player1","password":"wrong"}'
expect "вхід через app-a"                       200 -X POST "$A/v1/auth/login" -H "$JSON" -d '{"login":"player1","password":"player-pass"}'
T1=$(field access_token); P1="Authorization: Bearer $T1"
[ -n "$(field expires_at)" ] && echo "OK   токен має строк дії expires_at" || { echo "FAIL немає expires_at"; fail=1; }
expect "GET /v1/me через app-b з тим самим токеном" 200 "$B/v1/me" -H "$P1"
check "роль гравця" "$(field role)" "user"
check "хеш токена в базі, а не сам токен" "$(sql "SELECT count(*) FROM session WHERE token_hash = '$T1'")" "0"
expect "заголовок X-User-Id більше не приймається" 401 "$B/v1/me" -H "X-User-Id: u-player1"
expect "запит без токена"                       401 "$A/v1/registrations/any"
P2="Authorization: Bearer $(token player2 player-pass)"
PS="Authorization: Bearer $(token organizer organizer-pass)"
expect "GET /v1/me організатора"                200 "$A/v1/me" -H "$PS"
check "роль організатора" "$(field role)" "staff"

echo "--- О3.2 Доступ до об'єктів"
expect "гравець 1 реєструється"                 201 -X POST "$A/v1/registrations" -H "$P1" -H "$(key)" -H "$JSON" -d '{"tournament_id":"t-cs2","nickname":"neo"}'
REG=$(field id)
expect "власник читає реєстрацію"               200 "$B/v1/registrations/$REG" -H "$P1"
expect "чужа реєстрація"                        404 "$B/v1/registrations/$REG" -H "$P2"
FOREIGN=$(field type)
expect "реєстрації немає"                       404 "$B/v1/registrations/no-such-id" -H "$P2"
check "однаковий 404 для чужого й відсутнього" "$(field type)" "$FOREIGN"
expect "власник змінює нікнейм"                 200 -X PATCH "$A/v1/registrations/$REG" -H "$P1" -H "$JSON" -d '{"nickname":"neo-one"}'
check "версія зросла" "$(field version)" "2"
expect "чужий гравець змінює нікнейм"           404 -X PATCH "$A/v1/registrations/$REG" -H "$P2" -H "$JSON" -d '{"nickname":"hacked"}'
expect "зміна стану"                            422 -X PATCH "$A/v1/registrations/$REG" -H "$P1" -H "$JSON" -d '{"status":"confirmed"}'
expect "зміна власника"                         422 -X PATCH "$A/v1/registrations/$REG" -H "$P1" -H "$JSON" -d '{"nickname":"neo-two","user_id":"u-player2"}'
expect "зміна версії"                           422 -X PATCH "$A/v1/registrations/$REG" -H "$P1" -H "$JSON" -d '{"nickname":"neo-two","version":7}'
expect "власник у тілі реєстрації"              422 -X POST "$A/v1/registrations" -H "$P2" -H "$(key)" -H "$JSON" -d '{"tournament_id":"t-cs2","nickname":"trinity","user_id":"u-player3"}'
check "реєстрація не змінилась" "$(sql "SELECT user_id || ' ' || nickname || ' ' || status || ' ' || version FROM registration WHERE id = '$REG'")" "u-player1 neo-one held 2"

echo "--- О3.2 Функція персоналу"
expect "гравець фіксує результат матчу"         403 -X POST "$A/v1/matches/m-final/result" -H "$P1" -H "$JSON" -d '{"winner_reg_id":"r-final-a"}'
expect "без токена"                             401 -X POST "$A/v1/matches/m-final/result" -H "$JSON" -d '{"winner_reg_id":"r-final-a"}'
expect "організатор: переможець не з цього матчу" 422 -X POST "$A/v1/matches/m-final/result" -H "$PS" -H "$JSON" -d '{"winner_reg_id":"r-other"}'
expect "організатор: матчу немає"               404 -X POST "$A/v1/matches/m-none/result" -H "$PS" -H "$JSON" -d '{"winner_reg_id":"r-final-a"}'
expect "організатор фіксує результат"           200 -X POST "$A/v1/matches/m-final/result" -H "$PS" -H "$JSON" -d '{"winner_reg_id":"r-final-a"}'
check "стан матчу" "$(field status)" "finished"
expect "результат фіксується один раз"          409 -X POST "$B/v1/matches/m-final/result" -H "$PS" -H "$JSON" -d '{"winner_reg_id":"r-final-b"}'
check "переможець у базі" "$(sql "SELECT winner_reg_id FROM match WHERE id = 'm-final'")" "r-final-a"

echo "--- О3.1 Вихід і строк дії"
expect "вихід через app-b"                      204 -X POST "$B/v1/auth/logout" -H "$P1"
expect "старий токен після виходу, app-a"       401 "$A/v1/me" -H "$P1"
sql "UPDATE session SET created_at = now() - interval '9 hours', expires_at = now() - interval '1 hour' WHERE user_id = 'u-player2';"
expect "токен після завершення строку"          401 "$A/v1/me" -H "$P2"

[ $fail = 0 ] && echo "Усі перевірки ЛР3 пройдено" || { echo "Є помилки"; exit 1; }
