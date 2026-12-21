integ() {                              
  docker compose -p kiko-telegram-demo \
     -f compose.integration.yaml "$@"
}

integ config --quiet

integ build runner-telegram

integ run --rm --no-deps --entrypoint /opt/parser-venv/bin/python --workdir /opt/parser runner-telegram -m src --login

integ up -d --build --wait web scheduler