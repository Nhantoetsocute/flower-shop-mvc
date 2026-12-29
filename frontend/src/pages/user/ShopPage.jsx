import { useEffect, useRef, useState } from 'react'
import { Eye, Flower2, Minus, Package, Plus, ScanLine, Search, Sparkles, X } from 'lucide-react'
import { Link } from 'react-router-dom'
import { useAuth } from '../../context/AuthContext'
import { useCart } from '../../context/CartContext'
import { api, errorMessage, imageUrl } from '../../services/api'

const flowerTypes = [
  ['', 'Tất cả'], ['hoaHong', 'Hoa Hồng'], ['huongDuong', 'Hoa Hướng Dương'],
  ['tulip', 'Hoa Tulip'], ['cucHoaMi', 'Hoa Cúc Họa Mi'], ['boCongAnh', 'Hoa Bồ Công Anh'],
]
const money = value => new Intl.NumberFormat('vi-VN').format(Number(value || 0)) + ' ₫'

export default function ShopPage() {
  const { user } = useAuth()
  const { add } = useCart()
  const admin = user?.vaiTro === 'quanTriVien'
  const [flowers, setFlowers] = useState([])
  const [filter, setFilter] = useState('')
  const [query, setQuery] = useState('')
  const [sort, setSort] = useState('moiNhat')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [selected, setSelected] = useState(null)
  const [amount, setAmount] = useState(1)
  const [toast, setToast] = useState('')
  const toastTimer = useRef(null)
  const aiPath = admin ? '/admin/ai-test' : '/ai-search'

  useEffect(() => {
    let active = true
    setLoading(true)
    setError('')
    api.get('/api/hoa', { params: { ...(filter ? { nhanAi: filter } : {}), ...(query.trim() ? { tuKhoa: query.trim() } : {}), sapXep: sort } })
      .then(({ data }) => { if (active) setFlowers(data) })
      .catch(err => { if (active) setError(errorMessage(err)) })
      .finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [filter, query, sort])

  useEffect(() => () => window.clearTimeout(toastTimer.current), [])
  const showToast = message => {
    setToast(message)
    window.clearTimeout(toastTimer.current)
    toastTimer.current = window.setTimeout(() => setToast(''), 3000)
  }
  const addFlower = (flower, count = 1) => {
    if (Number(flower.soLuongTon) < 1) return
    for (let i = 0; i < count; i += 1) add(flower)
    showToast(`Đã thêm ${count > 1 ? `${count} bó` : '1 bó'} ${flower.tenSanPham} vào giỏ hàng`)
    setSelected(null)
  }
  const openDetails = flower => { setSelected(flower); setAmount(1) }

  return <div className="shop-page">
    <section className="shop-hero">
      <div className="shop-hero-copy"><span className="shop-eyebrow"><Sparkles size={14}/> HOA TƯƠI MỖI NGÀY</span><h1>Chọn một đóa hoa để gửi điều bạn chưa kịp nói</h1><Link className="button white" to={aiPath}><ScanLine size={17}/> Tìm hoa bằng AI</Link></div>
      <div className="shop-hero-art" aria-hidden="true"><span>🌷</span><i>✿</i><b>✿</b></div>
    </section>
    {admin && <div className="shop-admin-notice"><span><Package size={17}/> Chế độ xem trước cửa hàng (Quản trị viên)</span><Link className="button secondary compact" to="/admin/products">Quản lý sản phẩm</Link></div>}
    <div className="shop-tools"><label className="search"><Search size={17}/><input placeholder="Tìm tên bó hoa hoặc mô tả..." value={query} onChange={event => setQuery(event.target.value)}/></label><select value={sort} onChange={event => setSort(event.target.value)} aria-label="Sắp xếp sản phẩm"><option value="moiNhat">Mới nhất</option><option value="giaTang">Giá: Thấp đến Cao</option><option value="giaGiam">Giá: Cao đến Thấp</option></select></div>
    <div className="shop-flower-filters">{flowerTypes.map(([value, label]) => <button key={value || 'all'} className={filter === value ? 'selected' : ''} onClick={() => setFilter(value)}>{label}</button>)}</div>
    {error && <div className="alert error">{error}<button className="alert-close" onClick={() => setError('')}><X size={15}/></button></div>}
    {loading ? <div className="empty">Đang tải sản phẩm…</div> : flowers.length ? <div className="shop-grid">{flowers.map(flower => <FlowerCard key={flower.id} flower={flower} admin={admin} onAdd={() => addFlower(flower)} onView={() => openDetails(flower)}/>)}</div> : <div className="empty panel">Chưa có sản phẩm phù hợp.</div>}
    {toast && <div className="shop-toast" role="status"><Flower2 size={18}/><span>{toast}</span><button aria-label="Đóng thông báo" onClick={() => { window.clearTimeout(toastTimer.current); setToast('') }}><X size={15}/></button></div>}
    {selected && <div className="modal-backdrop" onMouseDown={event => event.target === event.currentTarget && setSelected(null)}><div className="modal panel shop-detail-modal" role="dialog" aria-modal="true" aria-label={`Chi tiết ${selected.tenSanPham}`}><button className="modal-close" onClick={() => setSelected(null)} aria-label="Đóng"><X/></button>
      <FlowerImage flower={selected} className="shop-detail-image"/><div className="shop-detail-copy"><span className={`shop-flower-tag ${selected.nhanAi}`}>{selected.tenLoaiHoa || selected.nhanAi}</span><h2>{selected.tenSanPham}</h2><p>{selected.moTa || 'Một bó hoa tươi thắm được tuyển chọn và chăm chút cẩn thận.'}</p><strong>{money(selected.giaBan)}</strong><span className={`shop-stock ${Number(selected.soLuongTon) ? '' : 'out'}`}>{Number(selected.soLuongTon) > 0 ? `Còn ${selected.soLuongTon} bó` : 'Hết hàng'}</span>
        {!admin && Number(selected.soLuongTon) > 0 && <><div className="shop-quantity"><span>Số lượng</span><div><button onClick={() => setAmount(value => Math.max(1, value - 1))} disabled={amount <= 1} aria-label="Giảm số lượng"><Minus size={15}/></button><b>{amount}</b><button onClick={() => setAmount(value => Math.min(Number(selected.soLuongTon), value + 1))} disabled={amount >= Number(selected.soLuongTon)} aria-label="Tăng số lượng"><Plus size={15}/></button></div></div><button className="button primary full" onClick={() => addFlower(selected, amount)}><Plus size={16}/> Thêm vào giỏ hàng</button></>}
        {admin && <Link to="/admin/products" className="button secondary full"><Package size={16}/> Sửa trong kho</Link>}
      </div></div></div>}
  </div>
}

function FlowerImage({ flower, className = '' }) {
  const [failed, setFailed] = useState(!flower.hinhAnh)
  useEffect(() => setFailed(!flower.hinhAnh), [flower.hinhAnh])
  return <div className={`shop-flower-image ${className}`} role="img" aria-label={flower.tenSanPham || 'Hoa tươi'}>
    {!failed && flower.hinhAnh && <img src={imageUrl(flower.hinhAnh)} alt="" onError={() => setFailed(true)}/>}
    {failed && <div className="shop-image-fallback"><Flower2/></div>}
  </div>
}

function FlowerCard({ flower, admin, onAdd, onView }) {
  const label = flower.tenLoaiHoa || flower.nhanAi
  const soldOut = Number(flower.soLuongTon) < 1
  return <article className="shop-card"><div className="shop-card-image"><FlowerImage flower={flower}/><span className={`shop-flower-tag ${flower.nhanAi}`}>{label}</span>{soldOut && <span className="shop-sold-out">Hết hàng</span>}</div>
    <div className="shop-card-body"><h2>{flower.tenSanPham}</h2><p>{flower.moTa || 'Một bó hoa tươi thắm, được tuyển chọn cẩn thận.'}</p><div className="shop-card-meta"><strong>{money(flower.giaBan)}</strong>{!admin && <small className={soldOut ? 'out' : ''}>{soldOut ? 'Hết hàng' : `Còn ${flower.soLuongTon} bó`}</small>}</div>
      <div className="shop-card-actions"><button className="shop-detail-button" onClick={onView}><Eye size={15}/> Xem chi tiết</button>{admin ? <Link to="/admin/products" className="shop-edit-button">Sửa nhanh</Link> : <button className="shop-add-button" onClick={onAdd} disabled={soldOut} aria-label={`Thêm ${flower.tenSanPham} vào giỏ`}><Plus size={17}/></button>}</div>
    </div>
  </article>
}
