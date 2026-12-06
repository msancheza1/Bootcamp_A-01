import { expect, test, type Page } from '@playwright/test'

const adviserPassword = process.env.CARSYSTEM_E2E_ASESOR_PASSWORD
const managerPassword = process.env.CARSYSTEM_E2E_GERENCIA_PASSWORD

async function login(page: Page, role: 'asesor' | 'gerencia', password: string) {
  await page.goto('/ingresar')
  await page.getByLabel('Usuario').fill(role)
  await page.getByLabel('Contraseña').fill(password)
  await page.getByRole('button', { name: 'Ingresar' }).click()
  await expect(page.getByRole('navigation', { name: 'Portal de trabajo' })).toBeVisible()
}

test('asesor revisa Gemini, consulta stock, cierra venta y conserva los permisos', async ({ page }) => {
  test.skip(!adviserPassword, 'Requiere la cuenta de asesor de la base aislada')
  const products = await (await page.request.get('/api/products')).json()
  const item = products.find((entry: { stock: number }) => entry.stock > 1)
  expect(item).toBeTruthy()
  const stamp = Date.now()
  const create = async (quantity: number) => {
    const response = await page.request.post('/api/quotations', { data: {
      name: `Cliente CRM ${stamp}`, email: 'crm@example.com', phone: '3000000000', segment: 'taller',
      sku: item.sku, quantity, data_consent: true, follow_up: false,
    } })
    expect(response.status()).toBe(201)
    return await response.json()
  }
  const pending = await create(1000)
  const available = await create(1)
  await login(page, 'asesor', adviserPassword!)
  await expect(page.getByRole('heading', { name: 'Bandeja de cotizaciones' })).toBeVisible()
  await page.getByRole('searchbox', { name: 'Buscar cliente o referencia' }).fill(item.sku)
  await page.getByRole('button', { name: 'Kanban' }).click()
  await expect(page.locator('.kanban')).toBeVisible()
  const pendingCard = page.locator('.kanban-column.tone-pendiente article').filter({ hasText: `Cliente CRM ${stamp}` })
  await expect(pendingCard).toBeVisible()
  let fetches = 0
  await page.route(`**/api/quotations/${pending.id}`, async route => {
    const response = await route.fetch()
    const body = await response.json()
    if (body.status === 'pendiente') {
      body.ai_status = fetches++ ? 'gemini' : 'pendiente'
      body.draft = body.ai_status === 'gemini' ? 'Podemos revisar alternativas de abastecimiento.' : null
    }
    await route.fulfill({ response, json: body })
  })
  await pendingCard.getByRole('link', { name: 'Abrir cotización' }).click()
  await expect(page.getByText('Procesando', { exact: true })).toBeVisible()
  await expect(page.getByText(/Faltan \d+ unidades/)).toBeVisible()
  await expect(page.getByRole('option', { name: 'Ganada' })).toBeDisabled()
  await page.getByRole('button', { name: 'Actualizar borrador' }).click()
  await expect(page.getByText('Borrador generado', { exact: true })).toBeVisible()
  await expect(page.getByLabel('Respuesta para el cliente')).toHaveValue('Podemos revisar alternativas de abastecimiento.')
  await page.getByLabel('Respuesta para el cliente').fill('Revisaremos la disponibilidad con el equipo de bodega.')
  await page.getByRole('button', { name: 'Confirmar respuesta' }).click()
  await page.getByRole('button', { name: 'Enviar a comunicaciones' }).click()
  await expect(page.getByText('Respuesta confirmada', { exact: true })).toBeVisible()
  await expect(page.getByRole('heading', { name: 'Comunicaciones' })).toBeVisible()
  await page.goto(`/bandeja/${available.id}`)
  const outcome = page.getByRole('combobox', { name: 'Resultado' })
  await expect(page.getByRole('option', { name: 'Ganada' })).toBeEnabled()
  await outcome.selectOption('ganada')
  await page.getByLabel('Motivo').fill('Venta confirmada por la prueba aislada.')
  await page.getByRole('button', { name: 'Cerrar cotización' }).click()
  await page.getByRole('button', { name: 'Registrar cierre' }).click()
  await expect(page.getByText('Cierre registrado.')).toBeVisible()
  const product = await (await page.request.get(`/api/products/${item.sku}`)).json()
  expect(product.stock).toBe(item.stock - 1)
  await page.getByRole('link', { name: 'Consultar catálogo' }).click()
  await expect(page.getByRole('link', { name: 'Portal del equipo' })).toBeVisible()
  await page.goto('/gestion/precios')
  await expect(page.getByRole('heading', { name: 'Acceso restringido' })).toBeVisible()
  await page.setViewportSize({ width: 390, height: 844 })
  const toggle = page.getByRole('button', { name: 'Abrir menú' })
  await expect(toggle).toBeVisible()
  await toggle.click()
  await page.getByRole('link', { name: 'Gestión comercial', exact: true }).click()
  await expect(page.getByRole('heading', { name: 'Bandeja de cotizaciones' })).toBeVisible()
  await expect(toggle).toBeVisible()
})

test('gerencia usa el dashboard, filtra inventario, guarda precios y consulta auditoría', async ({ page }) => {
  test.skip(!managerPassword, 'Requiere la cuenta de gerencia de la base aislada')
  await login(page, 'gerencia', managerPassword!)
  await expect(page.getByRole('heading', { name: 'Resumen de gerencia' })).toBeVisible()
  await expect(page.getByRole('heading', { name: 'Alertas de inventario' })).toBeVisible()
  await page.getByRole('link', { name: 'Inventario', exact: true }).click()
  await page.getByRole('searchbox', { name: 'Buscar en inventario' }).fill('alternador')
  await expect(page.getByText('1 referencia', { exact: true })).toBeVisible()
  await expect(page.getByRole('link', { name: 'Ver movimientos' })).toBeVisible()
  await page.getByRole('link', { name: 'Precios y ofertas', exact: true }).click()
  const product = await (await page.request.get('/api/products/EL-402')).json()
  const price = page.getByRole('spinbutton', { name: 'Precio en COP' })
  await page.getByRole('combobox', { name: 'Referencia', exact: true }).first().selectOption('EL-402')
  await price.fill(String(product.price_cop + 1000))
  await page.getByRole('button', { name: 'Guardar precio' }).click()
  await expect(page.getByRole('dialog', { name: 'Confirmar cambio comercial' })).toBeVisible()
  await page.getByRole('button', { name: 'Aplicar cambio' }).click()
  await expect(page.getByText('Cambio comercial guardado.')).toBeVisible()
  expect((await (await page.request.get('/api/products/EL-402')).json()).price_cop).toBe(product.price_cop + 1000)
  await page.getByRole('link', { name: 'Seguridad y auditoría' }).click()
  await expect(page.getByRole('cell', { name: 'precio', exact: true }).first()).toBeVisible()
})
