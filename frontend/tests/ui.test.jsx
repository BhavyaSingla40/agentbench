import React from 'react'
import {renderToStaticMarkup} from 'react-dom/server'
import {test,expect} from 'vitest'
import {Load,Table,Field} from '../src/ui'
test('empty results and API errors are visible',()=>{
 expect(renderToStaticMarkup(<Table rows={[]} columns={[]}/>)).toContain('No matching records')
 expect(renderToStaticMarkup(<Load query={{error:'Provider offline'}}>unused</Load>)).toContain('Provider offline')
})
test('controls receive accessible labels',()=>{
 const html=renderToStaticMarkup(<Field label="Dataset"><select><option>Support</option></select></Field>)
 expect(html).toMatch(/aria-labelledby=/)
 expect(html).toContain('Dataset')
})
