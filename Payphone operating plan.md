# Programming and running our payphone with mmumblephone

**First decision — identify the phone.** Record the manufacturer, model, control board revision and firmware before buying equipment. The [compatibility matrix](https://github.com/jxburros/mmumblephone/blob/HEAD/docs/compatibility.md) identifies two hardware-tested Nortel Millennium Multi-Pay combinations, V1.0 Control PCP with firmware 1.20 and V1.1 with 2.11. Other Millennium versions may have gaps. For Protel and Elcotel, the project offers some file tools but lists direct programming as planned.

## What runs where

The payphone handles calls and coins. A phone line or internet calling service connects callers to outside numbers. A computer running mmumblephone answers a separate call **from the payphone** to deliver settings and collect records. The browser is our control panel. We can change messages, prices, operating hours, free and blocked numbers, and speed dials without writing code. This process does not update the phone’s firmware.

## Choose a connection

| Route | What we need | When to choose it |
| --- | --- | --- |
| Physical modem | An analog line for the phone and a second line or extension for a Bell 212A modem attached to the computer | Best starting point for the two tested Millennium configurations |
| Internet calling (SIP) | An analog telephone adapter (ATA) with a phone-side FXS port, a route to the manager through a phone system or SIP provider, and the built-in software modem | Worth testing if we already have VoIP equipment. It saves a modem and second analog line. The project reports software tests only for this route. |

For either route, verify the Millennium’s specified 24 V DC, 500 mA supply against the unit. Check the coin box and locked vault door sensors. The line must signal when the other party answers by reversing polarity so the phone knows when to collect or return coins. For SIP, use G.711 audio end to end, disable silence suppression, comfort noise, echo cancellation and T.38 fax switching, and start on a local network. [Hardware guide](https://github.com/jxburros/mmumblephone/blob/HEAD/MM_MANAGER.md) · [SIP settings](https://github.com/jxburros/mmumblephone#ata--pbx-configuration)

## First successful test

1. On the Mac, unpack the appropriate [release](https://github.com/jxburros/mmumblephone/releases) and launch `bin/mm_gui`. In **Manager**, select the modem or test the SIP connection. Set the number the phone will dial to reach the manager and start `mm_manager`.
2. Document any existing settings before installation. The manager cannot read back all the phone’s current settings. Review the proposed tables, especially local dialing and rates. Save a baseline and choose a distinctive welcome message.
3. Using the phone’s service menu, access code, PIN and housing key, follow the [installation prompts](https://github.com/jxburros/mmumblephone/blob/HEAD/MM_MANAGER.md#millennium-terminal-provisioning). Enter the phone’s 10-digit terminal number, 10-digit serial number and the separate manager number. Have the phone call the manager.
4. Under **Phones**, confirm the terminal ID and a complete download. Check the welcome message on the actual display. Acknowledgments confirm transfer. Seeing the message confirms the setting took effect.
5. Configure one free test number that the phone service can route. Verify connection, two-way audio and a call record on the next reporting call. Before enabling paid use, test an unanswered call for coin return and an answered call for the intended charge.

## Routine operation and support

- **Keep the manager reachable.** Leave the computer awake and the manager running for scheduled check-ins. Closing the browser tab is fine. After a restart, verify the manager is running and check the last successful contact.
- **Change one thing at a time.** Save a known-good configuration, edit the phone’s settings, then request a download from its service menu. Saving in the browser alone does not change the phone. Automatic updates at check-in (`-U`) are experimental and can defer reporting to the following call.
- **If a call-in fails**, check the dialed number and manager log first. If it answers but disconnects during transfer, check the audio settings or try the physical modem. For an out-of-service display, review alarms and inspect the coin box and vault door.
- **Keep a recovery copy.** Back up `tables/`, `config/` and `mm_manager.db` with the manager stopped. Keep call records and credentials private. To undo a change, restore the saved configuration, request another download and retest.

[Control panel and call-in guide](https://github.com/jxburros/mmumblephone#several-payphones-updates-and-call-ins)
