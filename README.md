# Bateria do ATK Mercury I

Mostra no Linux a porcentagem da bateria do fone ATK Mercury I conectado pelo
dongle USB (`373b:107c`), no terminal ou na barra superior.
O comando de terminal só precisa do Python 3.

## Instalação

Por padrão só o root acessa o dongle. A regra udev libera para o usuário logado:

```sh
sudo cp 70-atk-mercury.rules /etc/udev/rules.d/
sudo udevadm control --reload
sudo udevadm trigger --subsystem-match=hidraw --action=add
```

## Uso

```sh
./atk_battery.py      # ATK Mercury I: 73%
./atk_battery.py -q   # 73
```

## Barra superior

Precisa da extensão AppIndicators, que já vem no Ubuntu, e deste pacote:

```sh
sudo apt install gir1.2-ayatanaappindicator3-0.1
./atk_battery_indicator.py
```

Atualiza a cada 5 minutos. Se o fone não responder, mostra `--` e tenta de novo
a cada 30 segundos; o motivo aparece no menu. Depois de 10 falhas seguidas ele
para, e só volta a tentar quando você clicar em "Atualizar agora".

Para iniciar junto com a sessão, crie
`~/.config/autostart/atk-mercury-battery.desktop`, com o caminho completo do
script em `Exec`. Para desativar, apague esse arquivo.

## Limitações

- Só lê fones com firmware `0007` ou `0103`; em outra versão o script para com um erro.
- Não informa se o fone está carregando.

## Testes

```sh
python3 -m unittest
```

## Referências

O protocolo foi descoberto por outros projetos (para Windows):
[Joule](https://github.com/DillanCidral/Joule) e
[myfinder-device-battery](https://github.com/wushuai0802/myfinder-device-battery).
O firmware `0103` foi confirmado na
[issue #228 do Joule](https://github.com/DillanCidral/Joule/issues/228).
