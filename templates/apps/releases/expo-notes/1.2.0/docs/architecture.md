# Native client architecture

Screens own UI state, the typed client bounds HTTP requests,
and the public generated config names one explicit development backend. API/DB,
Metro and installed client are independently observed. OpenAPI-derived model/client
output is checked by checks/contract.cjs against contract/openapi.json; changing
Python models requires regenerating OpenAPI and updating the reviewed contract.
Run `node checks/contract.cjs --write` in the project toolchain. Review the
generated types and endpoints together with the client, tests and UI. Replace
sample features as the product evolves. No server secrets belong in any native artifact.
