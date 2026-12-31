import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { AlertTriangle, Check, CheckCircle2, Copy, LoaderCircle, XCircle } from 'lucide-react'
import { api, errorMessage } from '../../services/api'

const money = value => new Intl.NumberFormat('vi-VN').format(Number(value || 0)) + ' ₫'

export default function SepayPayment() {
  const { id } = useParams()
  const [order, setOrder] = useState(null)
  const [loadError, setLoadError] = useState('')
  const [cancelError, setCancelError] = useState('')
  const [confirming, setConfirming] = useState(false)
  const [busy, setBusy] = useState(false)
  const [copied, setCopied] = useState('')

  useEffect(() => {
    let active = true
    let timer
    // Hẹn lượt sau khi lượt trước xong để các request không chồng nhau.
    const poll = async () => {
      try {
        const { data } = await api.get(`/api/don-hang/${id}/sepay`)
        if (!active) return
        setOrder(data)
        setLoadError('')
        if (data.daNhan > 0) setCancelError('')
        if (data.trangThaiThanhToan === 'daThanhToan' || data.trangThai === 'daHuy') return
      } catch (err) {
        if (!active) return
        const message = errorMessage(err)
        setLoadError(typeof message === 'string' ? message : 'Đường dẫn thanh toán không hợp lệ.')
        // Lỗi 4xx (sai đơn, hết phiên đăng nhập) hỏi lại cũng không khác.
        if (err.response?.status >= 400 && err.response.status < 500) return
      }
      timer = setTimeout(poll, 4000)
    }
    poll()
    return () => { active = false; clearTimeout(timer) }
  }, [id])

  const copy = async value => {
    try {
      await navigator.clipboard.writeText(value)
      setCopied(value)
    } catch { setCopied('') }
  }
  const cancel = async () => {
    setBusy(true)
    setCancelError('')
    try {
      await api.put(`/api/don-hang/${id}/huy`)
      setOrder(current => ({ ...current, trangThai: 'daHuy', chuyenKhoan: null }))
    } catch (err) {
      setCancelError(errorMessage(err))
    } finally {
      setBusy(false)
      setConfirming(false)
    }
  }

  const cancelled = order?.trangThai === 'daHuy'
  const paid = order?.trangThaiThanhToan === 'daThanhToan'
  const transfer = !cancelled && !paid ? order?.chuyenKhoan : null
  const status = !order ? (loadError ? '' : 'Đang tải thông tin thanh toán...')
    : cancelled ? 'Đơn hàng đã hủy'
      : paid ? 'Thanh toán thành công'
        : transfer ? 'Đang chờ chuyển khoản' : 'Đơn hàng hiện không thể thanh toán qua SePay'

  const row = (label, value, copyable) => <div className="flex items-center justify-between gap-3 py-2.5">
    <dt className="text-xs text-slate-500 dark:text-slate-400">{label}</dt>
    <dd className="flex items-center gap-2 break-all text-right text-sm font-semibold text-slate-700 dark:text-slate-100">{value}
      {copyable && <button onClick={() => copy(value)} aria-label={`Sao chép ${label.toLowerCase()}`} className="shrink-0 rounded-lg p-1.5 text-sky-600 hover:bg-sky-50 dark:text-sky-300 dark:hover:bg-slate-700">{copied === value ? <Check size={15}/> : <Copy size={15}/>}</button>}
    </dd>
  </div>

  return <div className="mx-auto max-w-md space-y-4 pb-10 font-sans">
    <section className="rounded-2xl border border-slate-100 bg-white p-5 text-center shadow-sm dark:border-slate-700/60 dark:bg-slate-800">
      <p className="text-xs font-bold uppercase tracking-wider text-sky-600 dark:text-sky-300">Thanh toán SePay</p>
      {order && <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">{order.maDonHang} · {money(order.tongTien)}</p>}
      {cancelled ? <XCircle className="mx-auto mt-4 text-rose-500" size={40}/> : paid ? <CheckCircle2 className="mx-auto mt-4 text-emerald-500" size={40}/> : !order && !loadError && <LoaderCircle className="mx-auto mt-4 animate-spin text-sky-600" size={30}/>}
      <h1 aria-live="polite" className="mt-3 text-lg font-bold text-slate-800 dark:text-white">{status}</h1>
      {cancelled && order.daNhan > 0 && <p className="mt-2 text-sm text-slate-600 dark:text-slate-300">Cửa hàng đã nhận {money(order.daNhan)}. Vui lòng liên hệ cửa hàng để được hoàn tiền.</p>}

      {transfer && <>
        {transfer.qrUrl.startsWith('https://vietqr.app/img?') && <img className="mx-auto mt-4 w-64 max-w-full rounded-xl bg-white p-2" src={transfer.qrUrl} alt={`Mã QR chuyển ${money(transfer.soTien)} với nội dung ${transfer.noiDung}`}/>}
        {order.daNhan > 0 && <p className="mt-3 rounded-xl bg-amber-50 p-3 text-sm text-amber-700 dark:bg-amber-950/40 dark:text-amber-300">Đã nhận {money(order.daNhan)}, còn thiếu {money(transfer.soTien)}.</p>}
        <dl className="mt-4 divide-y divide-slate-100 text-left dark:divide-slate-700">
          {row('Ngân hàng', transfer.nganHang)}
          {row('Số tài khoản', transfer.soTaiKhoan, true)}
          {transfer.chuTaiKhoan && row('Chủ tài khoản', transfer.chuTaiKhoan)}
          {row('Số tiền', money(transfer.soTien))}
          {row('Nội dung', transfer.noiDung, true)}
        </dl>
        <p className="mt-3 flex items-start gap-2 rounded-xl bg-sky-50 p-3 text-left text-xs leading-5 text-sky-800 dark:bg-sky-950/40 dark:text-sky-200"><AlertTriangle size={16} className="mt-0.5 shrink-0"/>Giữ nguyên nội dung và số tiền khi chuyển khoản. Đơn chưa nhận được tiền sẽ tự hủy sau {transfer.hetHanSauPhut} phút kể từ lúc đặt.</p>
      </>}
    </section>

    {(loadError || cancelError) && <div role="alert" className="rounded-xl border border-rose-200 bg-rose-50 p-3 text-sm text-rose-700 dark:border-rose-900 dark:bg-rose-950/40 dark:text-rose-300">{cancelError || loadError}</div>}

    <div className="flex flex-wrap items-center justify-center gap-2">
      <Link to="/my-orders" className="rounded-xl bg-sky-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-sky-700">Xem đơn hàng của tôi</Link>
      {transfer && !(order.daNhan > 0) && (confirming
        ? <>
          <span className="w-full text-center text-sm text-slate-600 dark:text-slate-300">Bạn chắc chắn muốn hủy đơn này?</span>
          <button disabled={busy} onClick={() => setConfirming(false)} className="rounded-xl border border-slate-200 px-4 py-2.5 text-sm font-medium text-slate-600 dark:border-slate-600 dark:text-slate-200">Quay lại</button>
          <button disabled={busy} onClick={cancel} className="rounded-xl bg-rose-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-rose-700 disabled:opacity-60">{busy ? 'Đang hủy...' : 'Xác nhận hủy'}</button>
        </>
        : <button onClick={() => setConfirming(true)} className="rounded-xl bg-rose-50 px-4 py-2.5 text-sm font-semibold text-rose-600 hover:bg-rose-600 hover:text-white dark:bg-rose-950/40 dark:text-rose-300 dark:hover:bg-rose-700 dark:hover:text-white">Hủy đơn hàng</button>)}
    </div>
  </div>
}
