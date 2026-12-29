// Copyright 2026 Simon Ostendorf
// SPDX-License-Identifier: Apache-2.0

import assert from 'node:assert/strict'
import test from 'node:test'
import { languageOf, withoutDefaultPrefix } from '../app/utils/language-path.ts'

const languages = ['en-US', 'de-DE']

test('languageOf reads the prefix and falls back to the default language', () => {
  assert.equal(languageOf('/de-DE/guides/uninstall', languages, 'en-US'), 'de-DE')
  assert.equal(languageOf('/guides/uninstall', languages, 'en-US'), 'en-US')
  assert.equal(languageOf('/de-DEx', languages, 'en-US'), 'en-US')
  assert.equal(languageOf('/', languages, 'en-US'), 'en-US')
})

test('withoutDefaultPrefix removes the prefix of the default language only', () => {
  assert.equal(withoutDefaultPrefix('/en-US/guides/uninstall', 'en-US'), '/guides/uninstall')
  assert.equal(withoutDefaultPrefix('/en-US', 'en-US'), '/')
  assert.equal(withoutDefaultPrefix('/de-DE/guides', 'en-US'), null)
  assert.equal(withoutDefaultPrefix('/en-USx', 'en-US'), null)
})

test('withoutDefaultPrefix never gives the address of another host', () => {
  assert.equal(withoutDefaultPrefix('/en-US//example.com', 'en-US'), '/example.com')
  assert.equal(withoutDefaultPrefix('/en-US/\\example.com', 'en-US'), '/example.com')
})
