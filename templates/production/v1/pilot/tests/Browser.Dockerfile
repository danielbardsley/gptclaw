FROM mcr.microsoft.com/playwright@sha256:bc72a8df40831ded821e3cbc79c318c21b44d6e51dff9fd89ace7a8249c5b462
WORKDIR /browser
RUN curl -fsSL --max-time 30 https://registry.npmjs.org/playwright-core/-/playwright-core-1.64.0.tgz -o playwright.tgz \
    && test "$(openssl dgst -sha512 -binary playwright.tgz | openssl base64 -A)" = 'T9r+MZkTECl2+oUcZ26YgZzTrYidTsIhYYkJix+6iDOymOb1FB2RLLSOxRGnZGv5DStt+aduIVbt+E8WygXYpg==' \
    && tar xzf playwright.tgz
