import { useEffect, useState } from 'react'
import { useLocation } from 'react-router-dom'
import { AlertCircle, ArrowLeft, CheckCircle2, Clock3, CreditCard, LoaderCircle, QrCode, ShieldCheck } from 'lucide-react'
import { api, errorMessage } from '../../services/api'

const money = value => new Intl.NumberFormat('vi-VN').format(Number(value || 0)) + ' ₫'

export default function VnpayGateway() {
  const location = useLocation(), params = new URLSearchParams(location.search)
  const maDonHang = params.get('maDonHang') || '', soTien = Number(params.get('soTien') || 0)
  const [tab, setTab] = useState('qr'), [seconds, setSeconds] = useState(900), [busy, setBusy] = useState(false), [error, setError] = useState('')
  const [card, setCard] = useState({ number: '', name: '', date: '', otp: '' })
  useEffect(() => { const interval = window.setInterval(() => setSeconds(value => Math.max(0, value - 1)), 1000); return () => window.clearInterval(interval) }, [])
  const time = `${String(Math.floor(seconds / 60)).padStart(2, '0')}:${String(seconds % 60).padStart(2, '0')}`
  const fillTestCard = () => setCard({ number: '9704198526191432198', name: 'NGUYEN VAN A', date: '07/15', otp: '123456' })
  const complete = async responseCode => {
    if (!maDonHang || !soTien) { setError('Thiếu thông tin đơn hàng trong phiên thanh toán.'); return }
    if (tab === 'card' && responseCode === '00' && (!card.number || !card.name || !card.date || !card.otp)) { setError('Vui lòng điền đủ thông tin thẻ và OTP thử nghiệm.'); return }
    setBusy(true); setError('')
    try {
      const suffix = Math.floor(10000000 + Math.random() * 90000000)
      const { data } = await api.post('/api/don-hang/vnpay/tao-phan-hoi-test', {
        maDonHang, vnp_ResponseCode: responseCode,
        vnp_TransactionNo: responseCode === '00' ? `VNP${suffix}` : '',
      })
      window.location.assign(data.redirectUrl)
    } catch (err) { setError(errorMessage(err)); setBusy(false) }
  }
  return <main className="vnpay-screen">
    <header className="vnpay-topbar"><div className="vnpay-brand"><b><span>V</span>NPAY</b><small>SANDBOX</small></div><div className="vnpay-countdown"><Clock3 size={16}/><span>Thời gian còn lại</span><b>{time}</b></div></header>
    <div className="vnpay-content"><div className="vnpay-title"><span><ShieldCheck size={15}/> CỔNG THANH TOÁN AN TOÀN</span><h1>Thanh toán đơn hàng</h1><p>Vui lòng hoàn tất giao dịch trong thời gian quy định.</p></div>
      <div className="vnpay-layout"><section className="vnpay-order-card"><div className="vnpay-card-heading"><div className="vnpay-shop-mark">F</div><div><b>FlowerAI Shop</b><small>Thông tin đơn hàng</small></div></div><div className="vnpay-order-lines"><div><span>Mã đơn hàng</span><b>{maDonHang || '—'}</b></div><div><span>Nhà cung cấp</span><b>FlowerAI Shop</b></div><div><span>Nội dung thanh toán</span><b>Thanh toán đơn hàng {maDonHang}</b></div></div><div className="vnpay-amount"><span>Số tiền thanh toán</span><b>{money(soTien)}</b><small>Đã bao gồm các khoản phí</small></div><div className="vnpay-security"><ShieldCheck size={16}/> Giao dịch được bảo vệ bởi VNPAY Sandbox</div></section>
        <section className="vnpay-method-card"><div className="vnpay-method-head"><div><span>PHƯƠNG THỨC THANH TOÁN</span><h2>Chọn cách thanh toán</h2></div><b className="vnpay-logo-small">VNPAY</b></div><div className="vnpay-tabs"><button className={tab === 'qr' ? 'active' : ''} onClick={() => { setTab('qr'); setError('') }}><QrCode size={17}/>VNPAY-QR</button><button className={tab === 'card' ? 'active' : ''} onClick={() => { setTab('card'); setError('') }}><CreditCard size={17}/>Thẻ ATM / Ngân hàng</button></div>
          {tab === 'qr' ? <div className="vnpay-qr-pane"><img src={`https://api.qrserver.com/v1/create-qr-code/?size=220x220&data=${encodeURIComponent(`FlowerAI|${maDonHang}|${soTien}|VNPAY-SANDBOX`)}`} alt="Mã QR thanh toán sandbox"/><b>Mở ứng dụng ngân hàng để quét mã</b><p>Kiểm tra chính xác mã đơn hàng và số tiền trước khi xác nhận.</p><div className="vnpay-apps"><span>VNPAY</span><span>NAPAS</span><span>QR</span></div></div> : <div className="vnpay-card-pane"><div className="vnpay-sandbox-note"><AlertCircle size={15}/> Môi trường thử nghiệm NCB Sandbox</div><button className="vnpay-fill-card" onClick={fillTestCard}>Điền nhanh thẻ test</button><label>Số thẻ<input inputMode="numeric" value={card.number} onChange={e => setCard({ ...card, number: e.target.value })} placeholder="9704 xxxx xxxx xxxx"/></label><label>Tên chủ thẻ<input value={card.name} onChange={e => setCard({ ...card, name: e.target.value })} placeholder="NGUYEN VAN A"/></label><div className="vnpay-card-row"><label>Ngày phát hành<input value={card.date} onChange={e => setCard({ ...card, date: e.target.value })} placeholder="MM/YY"/></label><label>Mã OTP<input inputMode="numeric" value={card.otp} onChange={e => setCard({ ...card, otp: e.target.value })} placeholder="123456"/></label></div><p className="vnpay-test-hint">Thẻ thử: 9704198526191432198 · NGUYEN VAN A · 07/15 · OTP 123456</p></div>}
          {error && <div className="vnpay-error"><AlertCircle size={15}/>{error}</div>}
          <div className="vnpay-actions"><button className="vnpay-confirm" disabled={busy || seconds === 0} onClick={() => complete('00')}>{busy ? <LoaderCircle className="animate-spin" size={17}/> : <CheckCircle2 size={17}/>} Xác nhận thanh toán</button><button className="vnpay-cancel" disabled={busy} onClick={() => complete('24')}><ArrowLeft size={16}/> Hủy thanh toán</button></div><p className="vnpay-demo-caption">Giao diện mô phỏng · Không phát sinh giao dịch tiền thật</p>
        </section></div>
    </div>
  </main>
}
