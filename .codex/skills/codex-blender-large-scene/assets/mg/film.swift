import Foundation
import CoreGraphics
import CoreText
import ImageIO
import Darwin

// All dimensions use a 1920 x 1080 design grid. The final master scales the grid to 2560 x 1440.
let args=CommandLine.arguments
let preview = args[1]=="still"
let plan=try! JSONSerialization.jsonObject(with:Data(contentsOf:URL(fileURLWithPath:"plan.json"))) as! [String:Any]
let W=plan["width"] as! Int, H=W*9/16, total=plan["count"] as! Int
let fps=(plan["fps"] as! NSNumber).doubleValue
let dur=(plan["length"] as! NSNumber).doubleValue
let shots=plan["shots"] as! [[String:Any]]
let project=plan["project"] as! String, hero=plan["hero"] as! String, draft=plan["early"] as! String
let title=plan["title"] as! [String]
let hasBrand=plan["brand"] as! Bool
let base=URL(fileURLWithPath:FileManager.default.currentDirectoryPath)
let colorSpace=CGColorSpace(name:CGColorSpace.sRGB)!
let bitmap=CGBitmapInfo.byteOrder32Little.rawValue | CGImageAlphaInfo.premultipliedFirst.rawValue
func context(_ w:Int,_ h:Int)->CGContext{CGContext(data:nil,width:w,height:h,bitsPerComponent:8,bytesPerRow:w*4,space:colorSpace,bitmapInfo:bitmap)!}
let c=context(W,H)
let bg=0x0C0D0E,paper=0xF5F4EF,hot=0xFF4C2B,ice=0x57CEDC,dim=0xA8ADB0,rule=0x383A3B,ink=0x101011
let sans="PingFangSC-Semibold",regular="PingFangSC-Regular",hl="HelveticaNeue-Bold",mono="Menlo-Regular",bold="HelveticaNeue-Medium"
func cl(_ n:Int,_ a:Double=1)->CGColor{CGColor(colorSpace:colorSpace,components:[Double(n>>16&255)/255,Double(n>>8&255)/255,Double(n&255)/255,a])!}
struct R{var x,y,w,h:Double;init(_ x:Double,_ y:Double,_ w:Double,_ h:Double){self.x=x;self.y=y;self.w=w;self.h=h}
 var end:Double{x+w};var bot:Double{y+h};var cx:Double{x+w/2};var cy:Double{y+h/2}
 var rect:CGRect{CGRect(x:x,y:y,width:w,height:h)}
 func shift(_ dx:Double,_ dy:Double)->R{R(x+dx,y+dy,w,h)}
}
func clip(_ r:R,_ draw:()->Void){if r.w<0.1 || r.h<0.1{return};c.saveGState();c.clip(to:r.rect);draw();c.restoreGState()}
func sat(_ t:Double)->Double{max(0,min(1,t))}
func ease(_ t:Double)->Double{let v=sat(t);return v*v*(3-2*v)}
func sm(_ t:Double,_ s:Double,_ len:Double)->Double{ease((t-s)/len)}
func out(_ t:Double,_ s:Double=0,_ len:Double=0.42)->Double{1-pow(1-sat((t-s)/len),4)}
func fade(_ v:Double,_ draw:()->Void){if v<=0{return};c.saveGState();c.setAlpha(sat(v));draw();c.restoreGState()}
func rect(_ r:R,_ col:Int,_ opacity:Double=1){c.setFillColor(cl(col,opacity));c.fill(r.rect)}
func line(_ x:Double,_ y:Double,_ x1:Double,_ y1:Double,_ col:Int,_ w:Double=1,_ al:Double=1){c.setStrokeColor(cl(col,al));c.setLineWidth(w);c.move(to:CGPoint(x:x,y:y));c.addLine(to:CGPoint(x:x1,y:y1));c.strokePath()}
func ring(_ x:Double,_ y:Double,_ radius:Double,_ col:Int,_ th:Double=1.5,_ alpha:Double=1){c.setStrokeColor(cl(col,alpha));c.setLineWidth(th);c.strokeEllipse(in:CGRect(x:x-radius,y:y-radius,width:2*radius,height:2*radius))}
func border(_ r:R,_ col:Int=rule,_ w:Double=1){c.setStrokeColor(cl(col));c.setLineWidth(w);c.stroke(r.rect)}
func mark(_ x:Double,_ y:Double,_ l:Double=6,_ col:Int=dim){line(x-l,y,x+l,y,col,1.25);line(x,y-l,x,y+l,col,1.25)}
func corner(_ r:R,_ col:Int=hot,_ h:Double=23,_ lw:Double=2.6){for u in [1.0,-1.0]{for v in [1.0,-1.0]{let x=r.cx-u*r.w*0.5,y=r.cy-v*r.h*0.5;line(x,y,x+u*h,y,col,lw);line(x,y,x,y+v*h,col,lw)}}}
var fonts=[String:CTFont]()
@discardableResult func text(_ msg:String,_ x:Double,_ y:Double,_ sz:Double,_ col:Int=paper,_ name:String=sans,_ align:Double=0,_ kern:Double=0)->Double{
 let spec=name+String(sz)
 if fonts[spec]==nil {fonts[spec]=CTFontCreateWithName(name as CFString,sz,nil)}
 let dic:[CFString:Any]=[kCTFontAttributeName:fonts[spec]!,kCTForegroundColorAttributeName:cl(col),kCTKernAttributeName:kern]
 let l=CTLineCreateWithAttributedString(CFAttributedStringCreate(nil,msg as CFString,dic as CFDictionary))
 let width=CTLineGetTypographicBounds(l,nil,nil,nil)
 c.saveGState();c.translateBy(x:x-width*align,y:y+sz*0.86);c.scaleBy(x:1,y:-1);c.textMatrix = .identity;c.textPosition = .zero;CTLineDraw(l,c);c.restoreGState();return width
}
func up(_ msg:String,_ x:Double,_ y:Double,_ sz:Double,_ t:Double,_ col:Int=paper,_ name:String=sans,_ kern:Double=0){
 let a=out(t)
 clip(R(x-9,y-7,1930,sz*1.39)){text(msg,x,y+(1-a)*sz*1.36,sz,col,name,0,kern)}
}
var cache=[String:CGImage]()
func load(_ name:String)->CGImage{
 if let img=cache[name]{return img}
 let url=URL(fileURLWithPath:name)
 guard let src=CGImageSourceCreateWithURL(url as CFURL,nil),let image=CGImageSourceCreateImageAtIndex(src,0,[kCGImageSourceShouldCacheImmediately:true] as CFDictionary) else { fatalError("Missing "+name) }
 if cache.count>9 {cache.removeAll(keepingCapacity:true)}
 let tmp=context(image.width,image.height)
 tmp.setBlendMode(.copy);tmp.draw(image,in:CGRect(x:0,y:0,width:image.width,height:image.height))
 let img=tmp.makeImage()!;cache[name]=img;return img
}
func place(_ name:String,_ r:R,_ z:Double=1,_ u:Double=0.5,_ v:Double=0.5,_ fit:Bool=false){
 let img=load(name)
 let x=Double(img.width),y=Double(img.height)
 let mult=(fit ? min(r.w/x,r.h/y) : max(r.w/x,r.h/y))*z
 let w=x*mult,h=y*mult
 let dx=w<=r.w ? (r.w-w)/2 : min(0,max(r.w-w,r.w/2-w*u))
 let dy=h<=r.h ? (r.h-h)/2 : min(0,max(r.h-h,r.h/2-h*v))
 clip(r){c.translateBy(x:r.x+dx,y:r.y+dy+h);c.scaleBy(x:1,y:-1);c.draw(img,in:CGRect(x:0,y:0,width:w,height:h))}
}
func swipe(_ r:R,_ v:Double,_ draw:()->Void){
 let p=sat(v),x=r.x+r.w*p
 if p>=1{draw();return};if p<=0{return}
 clip(R(r.x,r.y,r.w*p,r.h)){draw()}
 rect(R(x-4,r.y,8,r.h),hot,0.22);line(x,r.y,x,r.bot,hot,2.6)
 for py in [r.y,r.bot-5]{rect(R(x-9,py,18,6),hot)}
}
let cast=[0xFF4D27,0x4FB6FF,0xB893FF,0x46E5BD,0xFF649E,0xFFCC40,0x65DDEC,0xB6E25B]
let movement=(try! JSONSerialization.jsonObject(with:Data(contentsOf:base.appendingPathComponent("movement.json")))) as! [[[Any]]]
let screen=R(80,100,1760,1760*1340/2740)
func pattern(_ t:Double){
 rect(R(0,0,1920,1080),bg)
 for j in -1...23{
  let x=80.0+Double(j)*80
  line(x,0,x,1080,0x424345,0.83,j%4==0 ? 0.73:0.53)
 }
 for j in 0...14{
  let y=Double(j)*80+20
  line(0,y,1920,y,0x414244,0.83,j%4==1 ? 0.72:0.54)
 }
 for i in 0...5 {for j in 0...2{mark(80+Double(i)*320,100+Double(j)*400,3.1,0x62666A)}}
}
func arrow(_ x:Double,_ y:Double,_ a:Double,_ co:Int,_ r:Double=2.3){
 line(x,y,x+a,y-a,co,r)
 line(x+a,y-a,x+a,y-a*0.27,co,r)
 line(x+a,y-a,x+0.27*a,y-a,co,r)
}
func glyph(_ x:Double,_ y:Double,_ a:Double,_ co:Int){
 rect(R(x,y,a,a),co)
 arrow(x+a*0.231,y+a*0.769,a*0.538,bg,a*0.089)
}
// Use the two transparent client PNGs. Discard only empty space around the signature.
let aixMark = hasBrand ? load("brand/aix.png"):nil
let baiMark = hasBrand ? load("brand/bai.png").cropping(to:CGRect(x:54,y:113,width:614,height:121)):nil
func signature(_ img:CGImage,_ x:Double,_ y:Double,_ width:Double){
 let h=Double(img.height)*width/Double(img.width)
 c.saveGState();c.interpolationQuality = .high
 c.translateBy(x:x,y:y+h*0.5);c.scaleBy(x:1,y:-1)
 c.draw(img,in:CGRect(x:0,y:0,width:width,height:h))
 c.restoreGState()
}
func header(_ t:Double){
 glyph(80,32,36,hot);text(project,133,33,min(32,228.0/Double(project.count)),paper,sans,0,0)
 text("CODEX  ×  BLENDER",395,38,21,paper,hl,0,0.45)
 text("多光标预演",646,39,21,dim,regular)
 text("This is a video effect",1544,39,21,0xC1C4C7,bold,1)
 rect(R(1559,40,4,20),hot)
 if let aixMark=aixMark,let baiMark=baiMark {signature(aixMark,1611,50,94)
 line(1722,40,1722,60,0x686B6E,1.2)
 signature(baiMark,1737,50,103)}
 let x=1260.0
 text(String(format:"%02d  %02d",Int(t),Int(t*fps)%Int(fps)),x,37,23,paper,mono,1)
 rect(R(x-42,42,4,4),hot);rect(R(x-42,53,4,4),hot)
 for f in 0...42 {
  let q=800+Double(f)*7.7
  line(q,59,q,59-(f%6==0 ? 16:8),Double(f)*dur/42<=t ? hot:0x64666A,2)
 }
}
func point(_ x:Double,_ y:Double,_ pen:Int,_ alpha:Double,_ press:Double,_ rot:Double,_ tag:String){
 let co=cast[pen]
 c.saveGState()
 c.translateBy(x:x,y:y)
 c.beginTransparencyLayer(auxiliaryInfo:nil)
 c.saveGState()
 c.rotate(by:rot-0.07)
 let scale=(1.0-0.19*press)*(pen==0 ? 1.12:0.98)
 c.scaleBy(x:scale,y:scale)
 c.setShadow(offset:CGSize(width:1.4,height:-2),blur:4,color:cl(0x000000,0.85))
 c.setLineJoin(.round);c.setFillColor(cl(co));c.setStrokeColor(cl(0xFFFFFF));c.setLineWidth(2.2)
 c.move(to:.zero)
 for (xx,yy) in [(8.7,29.8),(14.5,16.6),(28,12.7)]{c.addLine(to:CGPoint(x:xx,y:yy))}
 c.closePath();c.drawPath(using:.fillStroke);c.restoreGState()
 if !tag.isEmpty {
  let width=Double(tag.count)*18+18
  let tx=x+width>1814 ? -width-6:19.0
  let ty=y<894 ? 24.0 : -24.0
  rect(R(tx+1,ty+2,width,28),0x07080A,0.75)
  rect(R(tx,ty,width,28),co);text(tag,tx+9,ty+4,18,0x080B0E,sans)
 }
 c.endTransparencyLayer();c.restoreGState()
}
func swarm(_ f:Int,_ t:Double){
 let vv=movement[f]
 for q in vv.reversed(){
  func num(_ j:Int)->Double{(q[j] as! NSNumber).doubleValue}
  let x=num(0),y=num(1),pen=Int(num(2)),opacity=num(3),co=cast[pen],u=num(8)
  c.saveGState();c.setAlpha(opacity)
  if u<1.0{
   ring(num(6),num(7),6+32*out(u,0,1),co,2.6,1-u)
   ring(num(6),num(7),3+15*u,paper,1.7,0.72*(1-u))
  }
  point(x,y,pen,opacity,num(4),num(5),q[9] as! String)
  c.restoreGState()
 }
}
func chip(_ msg:String,_ x:Double,_ y:Double,_ fg:Int=paper,_ bc:Int=bg,_ fs:Double=21){
 let w=msg.reduce(0.0){$0+($1.isASCII ? fs*0.61:fs)}+31
 rect(R(x,y,w,fs+22),bc);text(msg,x+15,y+9,fs,fg,sans)
}
func bridge(_ x:Double,_ win:R,_ a:Double=1.0){
 fade(a){
 line(x,win.y-9,x,win.bot+9,hot,3.4)
 for p in [win.y-9,win.bot+3]{rect(R(x-13,p,26,6),hot)}
 let h=win.cy
 rect(R(x-20,h-19,40,38),hot)
 for n in [-1.0,1.0]{
  let p=x+n*12
  line(p,h,x+n*5,h-6,bg,2.3);line(p,h,x+n*5,h+6,bg,2.3)
 }
 }
}
func fitRect(_ file:String,_ r:R)->R{
 let im=load(file),a=Double(im.width)/Double(im.height)
 let h=min(r.h,r.w/a)
 return R(r.cx-h*a*0.5,r.cy-h*0.5,h*a,h)
}
func fitText(_ s:String,_ x:Double,_ y:Double,_ size:Double,_ width:Double,_ color:Int=paper,_ font:String=sans,_ t:Double=1){
 let line=CTLineCreateWithAttributedString(CFAttributedStringCreate(nil,s as CFString,[kCTFontAttributeName:CTFontCreateWithName(font as CFString,size,nil)] as CFDictionary))
 let actual=CTLineGetTypographicBounds(line,nil,nil,nil)
 let z=size*min(1,width/max(actual,1))
 up(s,x,y+(size-z)*0.45,z,t,color,font,0)
}
func intro(_ t:Double){
 let art=R(720,139,1120,802)
 let v=0.38+0.10*sin(0.43+t*2.32)-0.54*sm(t,1.37,0.77)
 let z=1.024+0.048*sm(t,0,2.45)
 clip(art){
  place(hero,art,z)
  clip(R(art.x,art.y,art.w*v,art.h)){place(draft,art,z)}
 }
 if v>0{bridge(art.x+v*art.w,art,sm(v,0,0.044))}
 fitText((plan["episode"] as! String)+"    /    "+project,80,145,28,560,hot)
 line(80,210,640,210,0x797B7C,1.5)
 fitText(title[0],76,233,111,562,paper,sans,t+0.34)
 fitText(title[1],71,339,151,564,hot,hl,t+0.25)
 fitText(title[2],77,512,93,562,paper,sans,t+0.18)
 text("FIRST PASS",82,662,25,dim,hl);arrow(271,685,19,hot,3)
 text("FINAL RENDER",317,662,25,dim,hl)
 let step=560/Double(shots.count)
 for j in shots.indices{
  let x=80+Double(j)*step,p=out(t+0.31,Double(j)*0.058,0.51)
  rect(R(x,883-97*p,step*0.8,97*p),j==min(shots.count-1,Int(t/2.2*Double(shots.count))) ? hot:0x303234)
  text(String(format:"%02d",j+1),x,911,19,dim,mono)
 }
 line(80,977,1840,977,rule)
 fitText(plan["subtitle"] as! String,80,1001,26,1220,paper,regular)
 text(String(format:"%.1f SEC     %d × %d",dur,W,H),1840,1004,20,dim,mono,1)
 corner(art,paper,13,1.7)
}
func take(_ t:Double){
 let j=shots.lastIndex(where:{($0["at"] as! NSNumber).doubleValue<=t}) ?? 0
 let shot=shots[j],u=t-(shot["at"] as! NSNumber).doubleValue,d=(shot["seconds"] as! NSNumber).doubleValue
 let list=shot["files"] as! [String]
 let file=list[min(list.count-1,max(0,Int(u/d*Double(list.count))))]
 let isProduct=shot["product"] as? Bool ?? false
 let stage=isProduct ? R(786,217,1054,726):screen
 let r=fitRect(file,stage)
 if isProduct{
  let a=R(80,132,675,811)
  rect(a,0x121416)
  line(a.x,a.y+82,a.end,a.y+82,rule)
  fitText(plan["productLabel"] as! String,109,156,28,386,hot)
  text("01   /   02",a.end-29,164,18,dim,mono,1)
  let well=R(a.x+22,a.y+107,a.w-44,a.h-238)
  let prod=plan["product"] as! String
  let ss=0.93+0.07*out(u,0,0.65)
  let box=fitRect(prod,well)
  place(prod,R(box.cx-box.w*ss/2,box.cy-box.h*ss/2,box.w*ss,box.h*ss),1,0.5,0.5,true)
  line(a.x,a.bot-102,a.end,a.bot-102,rule)
  fitText(plan["productName"] as! String,a.x+29,a.bot-78,44,611,paper,sans,u+0.11)
  corner(a,hot,17,2.2)
  fitText("02    /    BLENDER",stage.x,159,25,660,dim,hl)
 }
 rect(r,0x101213)
 if let before=shot["from"] as? String{
  let p=sm(u,d*0.17,d*0.55)
  place(before,r,1,0.5,0.5,true)
  swipe(r,p){place(file,r,1,0.5,0.5,true)}
 }else{place(file,r,1,0.5,0.5,true)}
 border(r,0x515354);corner(r,paper,12,1.6)
 text(String(format:"%02d",j+1),80,992,45,hot,hl)
 text(String(format:"/ %02d",shots.count),145,1006,22,dim,mono)
 fitText(shot["name"] as! String,237,993,38,217,paper,sans,u+0.084)
 line(477,995,477,1037,0x696A6B,1.3)
 fitText(shot["note"] as! String,509,1001,29,1310,paper,regular,u+0.08)
}
func finale(_ t:Double){
 let r=fitRect(hero,R(80,125,1760,823)),u=t-dur+8
 let v=sat(1-sm(u,0.41,1.08)+sm(u,2.14,2.14))
 place(draft,r,1,0.5,0.5,true)
 clip(R(r.x,r.y,v*r.w,r.h)){place(hero,r)}
 if v>0.001 && v<0.999{bridge(r.x+r.w*v,r)}
 if u<4.24 {
  if v>0.17{chip("最终渲染",r.x+20,r.y+22)}
  if v<0.83{chip("早期试渲",r.end-145,r.y+22)}
 }
 corner(r,paper,18,2)
 if u<4.6{
  text("同机位对照",80,984,42,paper,sans);text("FIRST PASS    /    FINAL",1840,1002,24,hot,hl,1)
 }else{
  fitText(title.joined(separator:" "),80,980,46,1170,paper,sans,u-4.55)
  fitText(project,1321,989,35,519,hot)
 }
}
func draw(_ frame:Int){
 let t=Double(frame)/fps
 c.saveGState();c.translateBy(x:0,y:Double(H));c.scaleBy(x:Double(W)/1920,y:Double(W)/(-1920));c.interpolationQuality = .high
 pattern(t)
 if t<2.4{intro(t)}else if t<dur-8{take(t)}else{finale(t)}
 header(t);swarm(frame,t)
 if t>=2.24 && t<2.55{
  let w=1920*sm(t,2.24,0.157),x=1920*sm(t,2.4,0.15)
  rect(R(x,98,w-x,866),hot)
 }
 c.restoreGState();c.flush()
}
let list=preview ? args.dropFirst(2).compactMap{Int($0)}:Array(0..<total)
for n in list{
 autoreleasepool{
  draw(n)
  if preview{
   let file=URL(fileURLWithPath:String(format:"%05d.png",n))
   let dst=CGImageDestinationCreateWithURL(file as CFURL,"public.png" as CFString,1,nil)!
   CGImageDestinationAddImage(dst,c.makeImage()!,nil)
   if !CGImageDestinationFinalize(dst){fatalError("PNG")}
  }else{
   FileHandle.standardOutput.write(Data(bytesNoCopy:c.data!,count:W*H*4,deallocator:.none))
  }
 }
}
