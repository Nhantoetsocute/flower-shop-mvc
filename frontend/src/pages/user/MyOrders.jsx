import { useCallback, useEffect, useMemo, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { AlertCircle, ArrowRight, Check, CheckCircle2, Clock3, Flower2, LoaderCircle, MapPin, PackageCheck, Phone, RefreshCw, Search, ShoppingBag, Truck, X } from 'lucide-react'
import { useCart } from '../../context/CartContext'
import { api, errorMessage, imageUrl } from '../../services/api'

const statusOptions = [
  ['all', 'Tất cả'], ['choXacNhan', 'Chờ xác nhận'], ['daXacNhan', 'Đã xác nhận'],
  ['dangGiao', 'Đang giao'], ['hoanThanh', 'Hoàn thành'], ['daHuy', 'Đã hủy'],
]
const progressSteps = [
  ['choXacNhan', 'Chờ xác nhận', Clock3], ['daXacNhan', 'Đã xác nhận', CheckCircle2],
  ['dangGiao', 'Đang giao', Truck], ['hoanThanh', 'Hoàn thành', PackageCheck],
]
const statusStyles = {
  choXacNhan: 'bg-amber-100 text-amber-700 dark:bg-amber-950/60 dark:text-amber-300',
  daXacNhan: 'bg-sky-100 text-sky-700 dark:bg-sky-950/60 dark:text-sky-300',
  dangGiao: 'bg-indigo-100 text-indigo-700 dark:bg-indigo-950/60 dark:text-indigo-300',
  hoanThanh: 'bg-emerald-100 text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300',
  daHuy: 'bg-rose-100 text-rose-700 dark:bg-rose-950/60 dark:text-rose-300',
}
const statusLabels = Object.fromEntries(statusOptions.slice(1))
const money = value => new Intl.NumberFormat('vi-VN').format(Number(value || 0)) + ' ₫'

function formatDate(value) {
  if (!value) return '—'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return '—'
  return new Intl.DateTimeFormat('vi-VN', {
    day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit', hour12: false,
  }).format(date).replace(',', ' •')
}

export default function MyOrders() {
  const { add } = useCart()
  const navigate = useNavigate()
  const [orders, setOrders] = useState([])
  const [loading, setLoading] = useState(true)
  const [refreshing, setRefreshing] = useState(false)
  const [error, setError] = useState('')
  const [toast, setToast] = useState('')
  const [query, setQuery] = useState('')
  const [filter, setFilter] = useState('all')
  const [cancelTarget, setCancelTarget] = useState(null)
  const [detailOrder, setDetailOrder] = useState(null)
  const [busy, setBusy] = useState(false)

  const load = useCallback(async (quiet = false) => {
    quiet ? setRefreshing(true) : setLoading(true)
    setError('')
    try {
      const { data } = await api.get('/api/don-hang/cua-toi')
      setOrders(Array.isArray(data) ? data : [])
    } catch (err) {
      setError(errorMessage(err))
    } finally {
      setLoading(false)
      setRefreshing(false)
    }
  }, [])
  useEffect(() => { load() }, [load])

  const counts = useMemo(() => Object.fromEntries([
    ['all', orders.length], ...statusOptions.slice(1).map(([key]) => [key, orders.filter(order => order.trangThai === key).length]),
  ]), [orders])
  const stats = [
    { label: 'Tổng đơn đã đặt', value: orders.length, icon: ShoppingBag, color: 'bg-sky-50 text-sky-700 dark:bg-sky-950/40 dark:text-sky-300' },
    { label: 'Chờ xác nhận', value: counts.choXacNhan || 0, icon: Clock3, color: 'bg-amber-50 text-amber-700 dark:bg-amber-950/40 dark:text-amber-300' },
    { label: 'Đang giao hàng', value: counts.dangGiao || 0, icon: Truck, color: 'bg-indigo-50 text-indigo-700 dark:bg-indigo-950/40 dark:text-indigo-300' },
    { label: 'Đã hoàn thành', value: counts.hoanThanh || 0, icon: CheckCircle2, color: 'bg-emerald-50 text-emerald-700 dark:bg-emerald-950/40 dark:text-emerald-300' },
  ]
  const visible = useMemo(() => orders.filter(order => {
    if (filter !== 'all' && order.trangThai !== filter) return false
    const term = query.trim().toLocaleLowerCase('vi')
    if (!term) return true
    return `${order.maDonHang || ''} ${(order.chiTiet || []).map(item => item.sanPham?.tenSanPham || '').join(' ')}`.toLocaleLowerCase('vi').includes(term)
  }), [orders, filter, query])

  const notify = message => {
    setToast(message)
    window.setTimeout(() => setToast(''), 3500)
  }
  const cancelOrder = async () => {
    if (!cancelTarget) return
    setBusy(true)
    try {
      const { data } = await api.put(`/api/don-hang/${cancelTarget.id}/huy`)
      setCancelTarget(null)
      notify(data.thongBao || 'Đã hủy đơn hàng thành công')
      await load(true)
    } catch (err) {
      setCancelTarget(null)
      await load(true)
      setError(errorMessage(err))
    } finally {
      setBusy(false)
    }
  }
  const payAgain = async order => {
    setBusy(true); setError('')
    try {
      const { data } = await api.post(`/api/don-hang/${order.id}/thanh-toan-lai-vnpay`)
      if (data.paymentUrl.startsWith('/')) navigate(data.paymentUrl)
      else window.location.href = data.paymentUrl
    } catch (err) { setError(errorMessage(err)) } finally { setBusy(false) }
  }
  const buyAgain = order => {
    let addedCount = 0
    let skippedCount = 0
    for (const item of order.chiTiet || []) {
      const product = item.sanPham
      if (!product || Number(product.dangMoBan) !== 1 || Number(product.soLuongTon) < 1) {
        skippedCount += 1
        continue
      }
      const count = Math.min(Number(item.soLuong) || 1, Number(product.soLuongTon))
      add(product, count)
      addedCount += count
    }
    if (!addedCount) {
      notify('Sản phẩm trong đơn này hiện đã hết hàng hoặc ngừng bán.')
      return
    }
    notify(skippedCount ? `Đã thêm ${addedCount} sản phẩm còn bán; một số sản phẩm không còn hàng.` : `Đã thêm ${addedCount} sản phẩm vào giỏ hàng.`)
    navigate('/cart')
  }

  return <div className="my-orders mx-auto max-w-6xl space-y-6 pb-10 font-sans">
    <section className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
      {stats.map(({ label, value, icon: Icon, color }) => <article key={label} className={`rounded-2xl border border-white/70 p-4 shadow-sm dark:border-slate-700/60 ${color}`}>
        <div className="flex items-center justify-between"><span className="text-xs font-semibold">{label}</span><Icon size={18}/></div>
        <b className="mt-3 block text-2xl">{value}</b>
      </article>)}
    </section>

    <section className="space-y-4">
      <div className="flex flex-col gap-3 sm:flex-row">
        <label className="flex min-h-11 flex-1 items-center gap-2 rounded-xl border border-slate-200 bg-white px-3 text-slate-400 shadow-sm dark:border-slate-700 dark:bg-slate-800">
          <Search size={17}/><input className="w-full bg-transparent text-sm text-slate-700 outline-none placeholder:text-slate-400 dark:text-slate-100" placeholder="Tìm mã đơn hoặc tên sản phẩm..." value={query} onChange={event => setQuery(event.target.value)}/>
        </label>
        <button className="inline-flex min-h-11 items-center justify-center gap-2 rounded-xl border border-slate-200 bg-white px-4 text-sm font-medium text-slate-600 hover:bg-slate-50 disabled:opacity-60 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200 dark:hover:bg-slate-700" onClick={() => load(true)} disabled={refreshing}>
          <RefreshCw size={16} className={refreshing ? 'animate-spin' : ''}/> Làm mới
        </button>
      </div>
      <div className="flex gap-2 overflow-x-auto pb-1">
        {statusOptions.map(([key, label]) => <button key={key} onClick={() => setFilter(key)} className={`inline-flex shrink-0 items-center gap-2 rounded-full px-3.5 py-2 text-xs font-semibold transition ${filter === key ? 'bg-sky-600 text-white shadow-sm' : 'bg-white text-slate-600 hover:bg-sky-50 dark:bg-slate-800 dark:text-slate-300 dark:hover:bg-slate-700'}`}>
          {label}<span className={`rounded-full px-1.5 py-0.5 text-[10px] ${filter === key ? 'bg-white/20' : 'bg-slate-100 dark:bg-slate-700'}`}>{counts[key] || 0}</span>
        </button>)}
      </div>
    </section>

    {error && <div className="flex items-center gap-2 rounded-xl border border-rose-200 bg-rose-50 p-3 text-sm text-rose-700 dark:border-rose-900 dark:bg-rose-950/40 dark:text-rose-300"><AlertCircle size={17}/>{error}<button className="ml-auto" onClick={() => setError('')} aria-label="Đóng thông báo"><X size={16}/></button></div>}
    {loading ? <div className="flex items-center justify-center gap-2 rounded-2xl border border-slate-100 bg-white p-12 text-sm text-slate-500 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300"><LoaderCircle className="animate-spin" size={19}/> Đang tải đơn hàng...</div>
      : orders.length === 0 ? <div className="rounded-2xl border border-dashed border-slate-300 bg-white px-5 py-14 text-center dark:border-slate-700 dark:bg-slate-800"><div className="mx-auto grid h-14 w-14 place-items-center rounded-2xl bg-sky-50 text-sky-600 dark:bg-sky-950/50 dark:text-sky-300"><ShoppingBag size={25}/></div><h2 className="mt-4 text-lg font-bold text-slate-800 dark:text-white">Bạn chưa có đơn hàng nào</h2><p className="mt-1 text-sm text-slate-500 dark:text-slate-400">Chọn một bó hoa thật đẹp và đơn hàng sẽ xuất hiện tại đây.</p><Link to="/shop" className="mt-5 inline-flex items-center gap-2 rounded-xl bg-sky-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-sky-700">Khám phá cửa hàng hoa <ArrowRight size={16}/></Link></div>
        : visible.length === 0 ? <div className="rounded-2xl border border-slate-100 bg-white p-10 text-center text-sm text-slate-500 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300">Không tìm thấy đơn hàng phù hợp.</div>
          : <div className="space-y-4">{visible.map(order => <OrderCard key={order.id} order={order} busy={busy} onDetails={() => setDetailOrder(order)} onCancel={() => setCancelTarget(order)} onRetryPayment={() => payAgain(order)} onBuyAgain={() => buyAgain(order)}/>)}</div>}

    {toast && <div role="status" className="fixed bottom-5 right-5 z-40 flex max-w-sm items-center gap-2 rounded-xl bg-slate-900 px-4 py-3 text-sm font-medium text-white shadow-xl dark:bg-slate-100 dark:text-slate-900"><Check size={17}/>{toast}</div>}
    {detailOrder && <OrderDetails order={detailOrder} onClose={() => setDetailOrder(null)}/>}
    {cancelTarget && <div className="fixed inset-0 z-50 grid place-items-center bg-slate-950/50 p-4" onMouseDown={event => event.target === event.currentTarget && !busy && setCancelTarget(null)}><div role="alertdialog" aria-modal="true" className="w-full max-w-md rounded-2xl bg-white p-6 shadow-2xl dark:bg-slate-800"><div className="grid h-11 w-11 place-items-center rounded-xl bg-rose-50 text-rose-600 dark:bg-rose-950/50 dark:text-rose-300"><AlertCircle size={22}/></div><h2 className="mt-4 text-lg font-bold text-slate-800 dark:text-white">Hủy đơn hàng?</h2><p className="mt-2 text-sm leading-6 text-slate-500 dark:text-slate-300">Bạn muốn hủy đơn <b className="text-slate-700 dark:text-white">{cancelTarget.maDonHang}</b>? Số lượng sản phẩm sẽ được hoàn lại kho.</p><div className="mt-6 flex justify-end gap-2"><button disabled={busy} className="rounded-xl border border-slate-200 px-4 py-2 text-sm font-medium text-slate-600 dark:border-slate-600 dark:text-slate-200" onClick={() => setCancelTarget(null)}>Quay lại</button><button disabled={busy} className="rounded-xl bg-rose-600 px-4 py-2 text-sm font-semibold text-white hover:bg-rose-700 disabled:opacity-60" onClick={cancelOrder}>{busy ? 'Đang hủy...' : 'Xác nhận hủy'}</button></div></div></div>}
  </div>
}

function OrderCard({ order, busy = false, onDetails, onCancel, onRetryPayment, onBuyAgain }) {
  const statusIndex = progressSteps.findIndex(([key]) => key === order.trangThai)
  return <article className="space-y-4 rounded-2xl border border-slate-100 bg-white p-5 shadow-sm dark:border-slate-700/60 dark:bg-slate-800">
    <header className="flex flex-col justify-between gap-3 sm:flex-row sm:items-start">
      <div><p className="text-sm font-bold text-sky-700 dark:text-sky-300">{order.maDonHang || `#${order.id}`}</p><p className="mt-1 text-xs text-slate-500 dark:text-slate-400">{formatDate(order.ngayTao)}</p></div>
      <div className="flex flex-wrap items-center gap-2"><span className={`rounded-full px-3 py-1.5 text-[11px] font-semibold ${order.trangThaiThanhToan === 'daThanhToan' ? 'bg-emerald-100 text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300' : 'bg-slate-100 text-slate-600 dark:bg-slate-700 dark:text-slate-300'}`}>{order.trangThaiThanhToan === 'daThanhToan' ? `Đã thanh toán${order.phuongThucThanhToan === 'chuyenKhoan' ? ' • VNPAY' : order.phuongThucThanhToan === 'sepay' ? ' • SePay' : ''}` : 'Chưa thanh toán'}</span><span className={`rounded-full px-3 py-1.5 text-[11px] font-semibold ${statusStyles[order.trangThai] || 'bg-slate-100 text-slate-600 dark:bg-slate-700 dark:text-slate-300'}`}>{statusLabels[order.trangThai] || order.trangThai}</span></div>
    </header>
    {order.trangThai !== 'daHuy' && <div className="overflow-x-auto py-1"><div className="flex min-w-[540px] items-start">{progressSteps.map(([key, label, Icon], index) => {
      const complete = index < statusIndex
      const current = index === statusIndex
      const connector = index < statusIndex ? 'after:bg-sky-500 dark:after:bg-sky-400' : 'after:bg-slate-200 dark:after:bg-slate-700'
      return <div key={key} className={`relative flex flex-1 flex-col items-center text-center ${index < progressSteps.length - 1 ? `after:absolute after:left-1/2 after:top-4 after:h-0.5 after:w-full after:translate-x-4 ${connector}` : ''}`}>
        <span className={`relative z-10 grid h-8 w-8 place-items-center rounded-full ${complete || current ? 'bg-sky-600 text-white' : 'bg-slate-100 text-slate-400 dark:bg-slate-700 dark:text-slate-500'}`}>{complete ? <Check size={15}/> : <Icon size={15}/>}</span>
        <span className={`mt-2 text-[10px] font-medium ${complete || current ? 'text-sky-700 dark:text-sky-300' : 'text-slate-400 dark:text-slate-500'}`}>{index + 1}. {label}</span>
      </div>
    })}</div></div>}
    <div className="divide-y divide-slate-100 dark:divide-slate-700">{(order.chiTiet || []).map((item, index) => <OrderLine key={item.id || index} item={item}/>)}</div>
    <footer className="flex flex-col justify-between gap-4 border-t border-slate-100 pt-4 dark:border-slate-700 sm:flex-row sm:items-center">
      <div><p className="text-xs text-slate-500 dark:text-slate-400">{order.phuongThucThanhToan === 'chuyenKhoan' ? 'Chuyển khoản' : order.phuongThucThanhToan === 'sepay' ? 'Chuyển khoản SePay' : 'Tiền mặt COD'}</p><p className="mt-0.5 text-lg font-bold text-slate-800 dark:text-white">{money(order.tongTien)}</p></div>
      <div className="flex flex-wrap gap-2"><button onClick={onDetails} className="rounded-xl border border-slate-200 px-3.5 py-2 text-xs font-medium text-slate-600 hover:bg-slate-50 dark:border-slate-600 dark:text-slate-200 dark:hover:bg-slate-700">Chi tiết hóa đơn</button>{order.phuongThucThanhToan === 'chuyenKhoan' && order.trangThaiThanhToan === 'chuaThanhToan' && order.trangThai === 'choXacNhan' && <button disabled={busy} onClick={onRetryPayment} className="rounded-xl bg-sky-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-sky-700 disabled:opacity-60">Thanh toán lại VNPAY</button>}{order.phuongThucThanhToan === 'sepay' && order.trangThaiThanhToan === 'chuaThanhToan' && order.trangThai === 'choXacNhan' && <Link to={`/payment/sepay/${order.id}`} className="rounded-xl bg-sky-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-sky-700">Thanh toán SePay</Link>}{order.trangThai === 'choXacNhan' && order.trangThaiThanhToan !== 'daThanhToan' && !(order.soTienDaNhan > 0) && <button onClick={onCancel} className="rounded-xl bg-rose-50 px-3.5 py-2 text-xs font-semibold text-rose-600 hover:bg-rose-600 hover:text-white dark:bg-rose-950/40 dark:text-rose-300 dark:hover:bg-rose-700 dark:hover:text-white">Hủy đơn hàng</button>}{['hoanThanh', 'daHuy'].includes(order.trangThai) && <button onClick={onBuyAgain} className="rounded-xl bg-sky-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-sky-700">Mua lại</button>}</div>
    </footer>
  </article>
}

function OrderLine({ item }) {
  const [failed, setFailed] = useState(!item.sanPham?.hinhAnh)
  useEffect(() => setFailed(!item.sanPham?.hinhAnh), [item.sanPham?.hinhAnh])
  const product = item.sanPham
  return <div className="flex items-center gap-3 py-3">
    <div className="grid h-14 w-14 shrink-0 place-items-center overflow-hidden rounded-xl bg-pink-50 text-pink-500 dark:bg-pink-950/30 dark:text-pink-300">{!failed && product?.hinhAnh ? <img className="h-full w-full object-cover" src={imageUrl(product.hinhAnh)} alt={product.tenSanPham || ''} onError={() => setFailed(true)}/> : <Flower2 size={23}/>}</div>
    <div className="min-w-0 flex-1"><p className="truncate text-sm font-semibold text-slate-700 dark:text-slate-100">{product?.tenSanPham || `Sản phẩm #${item.sanPhamHoaId}`}</p><p className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">{product?.tenLoaiHoa || 'Hoa tươi'} · x{item.soLuong}</p></div>
    <p className="shrink-0 text-right text-xs font-semibold text-slate-600 dark:text-slate-300">{money(item.donGia)}</p>
  </div>
}

function OrderDetails({ order, onClose }) {
  return <div className="fixed inset-0 z-50 grid place-items-center overflow-y-auto bg-slate-950/50 p-4" onMouseDown={event => event.target === event.currentTarget && onClose()}><section role="dialog" aria-modal="true" aria-labelledby="order-details-title" className="my-6 max-h-[90vh] w-full max-w-2xl overflow-y-auto rounded-2xl bg-white p-5 shadow-2xl dark:bg-slate-800 sm:p-7">
    <header className="flex items-start justify-between gap-3"><div><p className="text-xs font-bold uppercase tracking-wider text-sky-600 dark:text-sky-300">Chi tiết hóa đơn</p><h2 id="order-details-title" className="mt-1 text-xl font-bold text-slate-800 dark:text-white">{order.maDonHang}</h2><p className="mt-1 text-xs text-slate-500 dark:text-slate-400">{formatDate(order.ngayTao)}</p></div><button onClick={onClose} aria-label="Đóng" className="rounded-lg p-2 text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-700"><X size={19}/></button></header>
    <div className="mt-5 grid gap-3 rounded-xl bg-slate-50 p-4 text-sm dark:bg-slate-900/60 sm:grid-cols-2"><div><p className="text-[11px] text-slate-400">Người nhận</p><p className="mt-1 font-semibold text-slate-700 dark:text-slate-100">{order.tenNguoiNhan}</p></div><div className="flex items-center gap-2"><Phone size={15} className="text-sky-600"/><span className="text-slate-600 dark:text-slate-300">{order.sdtNguoiNhan}</span></div><div className="flex items-start gap-2 sm:col-span-2"><MapPin size={15} className="mt-0.5 shrink-0 text-sky-600"/><span className="text-slate-600 dark:text-slate-300">{order.diaChiGiao}</span></div>{order.phuongThucThanhToan === 'chuyenKhoan' && <div className="sm:col-span-2"><p className="text-[11px] font-bold text-sky-700 dark:text-sky-300">{order.trangThaiThanhToan === 'daThanhToan' ? 'Đã thanh toán • VNPAY' : 'Thanh toán qua VNPAY'}</p><p className="mt-1 text-xs text-slate-600 dark:text-slate-300">Mã giao dịch: {order.maGiaoDichVnpay || '—'} · Ngân hàng: {order.nganHangVnpay || '—'}</p></div>}{order.phuongThucThanhToan === 'sepay' && <div className="sm:col-span-2"><p className="text-[11px] font-bold text-sky-700 dark:text-sky-300">{order.trangThaiThanhToan === 'daThanhToan' ? 'Đã thanh toán • SePay' : 'Thanh toán qua SePay'}</p></div>}{order.ghiChu && <div className="sm:col-span-2"><p className="text-[11px] text-slate-400">Lời nhắn trên thiệp</p><p className="mt-1 whitespace-pre-wrap text-slate-600 dark:text-slate-300">{order.ghiChu}</p></div>}</div>
    <div className="mt-5">{(order.chiTiet || []).map((item, index) => <OrderLine key={item.id || index} item={item}/>)}</div>
    <div className="mt-4 flex items-center justify-between border-t border-slate-100 pt-4 dark:border-slate-700"><span className="text-sm text-slate-500 dark:text-slate-400">Tổng thanh toán · {order.phuongThucThanhToan === 'chuyenKhoan' ? 'Chuyển khoản' : order.phuongThucThanhToan === 'sepay' ? 'Chuyển khoản SePay' : 'Tiền mặt COD'}</span><b className="text-lg text-sky-700 dark:text-sky-300">{money(order.tongTien)}</b></div>
  </section></div>
}
