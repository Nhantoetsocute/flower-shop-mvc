import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import { useAuth } from './AuthContext'

const CartContext = createContext(null)

const readCart = key => {
  try {
    const saved = localStorage.getItem(key)
    if (saved !== null) {
      const parsed = JSON.parse(saved)
      return Array.isArray(parsed) ? parsed : []
    }

    // Migrate the old shared cart once into the currently active owner's cart.
    const legacy = localStorage.getItem('flowerCart')
    if (legacy !== null) {
      const parsed = JSON.parse(legacy)
      const migrated = Array.isArray(parsed) ? parsed : []
      localStorage.setItem(key, JSON.stringify(migrated))
      localStorage.removeItem('flowerCart')
      return migrated
    }
  } catch {
    localStorage.removeItem('flowerCart')
  }
  return []
}

export const CartProvider = ({ children }) => {
  const { user } = useAuth()
  const cartKey = `flowerCart:user:${user?.id ?? 'guest'}`
  const [cart, setCart] = useState(() => ({ key: cartKey, items: readCart(cartKey) }))
  const items = cart.key === cartKey ? cart.items : readCart(cartKey)

  useEffect(() => {
    if (cart.key !== cartKey) setCart({ key: cartKey, items })
  }, [cart.key, cartKey, items])
  useEffect(() => {
    localStorage.setItem(cartKey, JSON.stringify(items))
  }, [cartKey, items])

  const setItems = useCallback(value => {
    setCart(previous => {
      const currentItems = previous.key === cartKey ? previous.items : readCart(cartKey)
      const nextItems = typeof value === 'function' ? value(currentItems) : value
      return { key: cartKey, items: Array.isArray(nextItems) ? nextItems : [] }
    })
  }, [cartKey])

  const add = (flower, count = 1) => setItems((old) => {
    const available = Number(flower.soLuongTon || 0)
    if (available < 1) return old
    const found = old.find((item) => item.id === flower.id)
    const current = Number(found?.soLuong || 0)
    const next = Math.min(available, current + Math.max(1, Number(count) || 1))
    if (next <= current) return old
    return found
      ? old.map((item) => item.id === flower.id ? { ...item, ...flower, soLuong: next } : item)
      : [...old, { ...flower, soLuong: next }]
  })
  const quantity = useMemo(() => items.reduce((sum, item) => sum + item.soLuong, 0), [items])
  return <CartContext.Provider value={{ items, setItems, add, quantity }}>{children}</CartContext.Provider>
}
export const useCart = () => useContext(CartContext)
