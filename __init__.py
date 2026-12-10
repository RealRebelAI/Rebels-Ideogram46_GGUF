"""Experimental Ideogram 4.6 reference conditioning for native ComfyUI loaders."""
import inspect
import torch
import torch.nn.functional as F
import comfy.conds
import comfy.model_base
import comfy.ldm.ideogram4.model as native
import node_helpers

# Detect capabilities rather than relying on a ComfyUI version string.
_backend = native.Ideogram4Transformer2DModel
NATIVE_REFERENCES = (
    "ref_in_channels" in inspect.signature(_backend.__init__).parameters
    and "ref_latents" in inspect.signature(_backend._forward).parameters
    and hasattr(_backend, "_ref_to_tokens")
)

if not NATIVE_REFERENCES:
    Original = native.Ideogram4Transformer2DModel

    class Ideogram46(Original):
        def __init__(self, *args, operations=None, dtype=None, device=None, **kwargs):
            super().__init__(*args, operations=operations, dtype=dtype, device=device, **kwargs)
            dim = self.head_dim * kwargs.get("num_attention_heads", 18)
            self.ref_latent_proj = operations.Linear(512, dim, bias=True, dtype=dtype, device=device)
            self.reference_latent_indicator = operations.Embedding(2, dim, dtype=dtype, device=device)
            self.is_46 = False

        def _forward(self, x, timesteps, context=None, attention_mask=None, transformer_options={}, **kwargs):
            ref = kwargs.pop('ideogram46_reference', None)
            if not self.is_46:
                if ref is not None:
                    raise ValueError('Load Ideogram 4.6 weights containing all three reference tensors.')
                return super()._forward(x, timesteps, context, attention_mask, transformer_options, **kwargs)
            b, _, gh, gw = x.shape
            img = self._img_to_tokens(x)
            device, dtype = img.device, img.dtype
            nt = 0 if context is None else context.shape[1]
            parts = []
            pos = [torch.arange(nt, device=device)[:,None].expand(nt,3)]
            roles = [torch.zeros((b,nt),device=device,dtype=torch.long)]
            if nt:
                parts.append(self.llm_cond_proj(self.llm_cond_norm(context)))
            if ref is not None:
                # Packed conditioning: [B,N,515], last three values are relative MRoPE positions.
                if ref.ndim != 3 or ref.shape[-1] != 515:
                    raise ValueError('Invalid Ideogram 4.6 reference conditioning; re-encode images.')
                if ref.shape[1] > 20480:
                    raise ValueError('Reference token limit exceeded (20480).')
                parts.append(self.ref_latent_proj(ref[..., :512].to(device=device,dtype=dtype)))
                pos.append(ref[0,:,512:].to(device=device,dtype=torch.long)+nt)
                roles.append(torch.full((b,ref.shape[1]),5,device=device,dtype=torch.long))
            parts.append(self.input_proj(img))
            pos.append(self._image_position_ids(gh,gw,device))
            roles.append(torch.full((b,img.shape[1]),2,device=device,dtype=torch.long))
            h = torch.cat(parts,1)
            role = torch.cat(roles,1)
            h = h + self.embed_image_indicator((role==2).long(),out_dtype=h.dtype)
            h = h + self.reference_latent_indicator((role==5).long(),out_dtype=h.dtype)
            positions = torch.cat(pos,0)
            freqs = native.precompute_freqs_cis(self.head_dim,positions.T,self.rope_theta,rope_dims=self.mrope_section,interleaved_mrope=True,device=device)
            freqs = native._split_half_rope_matrix(freqs)
            mask = None
            if attention_mask is not None and nt:
                valid = torch.ones_like(role,dtype=torch.bool)
                valid[:,:nt] = attention_mask.reshape(b,nt).bool()
                allowed = (valid[:,:,None]==valid[:,None,:]).unsqueeze(1)
                mask = torch.zeros_like(allowed,dtype=h.dtype).masked_fill_(~allowed,-torch.finfo(h.dtype).max)
            t = 1.0-timesteps
            tc = self.t_embedding(t,dtype=dtype)
            if t.ndim==1: tc=tc.unsqueeze(1)
            ada = F.silu(self.adaln_proj(tc))
            for layer in self.layers:
                h=layer(h,mask,freqs,ada,transformer_options=transformer_options)
            return -self._tokens_to_img(self.final_layer(h[:,-img.shape[1]:],ada),gh,gw)

    # Register before ordinary loaders instantiate the transformer. No files are patched.
    if not getattr(native,'_rebels46_installed',False):
        native.Ideogram4Transformer2DModel = Ideogram46
        old_load = comfy.model_base.Ideogram4.load_model_weights
        old_conds = comfy.model_base.Ideogram4.extra_conds
        def load(self, sd, unet_prefix='', assign=False):
            m=self.diffusion_model
            keys=[unet_prefix+k for k in ('ref_latent_proj.weight','ref_latent_proj.bias','reference_latent_indicator.weight')]
            present=[k in sd for k in keys]
            if any(present) and not all(present): raise ValueError('Incomplete Ideogram 4.6 reference weights')
            m.is_46=all(present)
            if not m.is_46:
                del m.ref_latent_proj
                del m.reference_latent_indicator
            return old_load(self,sd,unet_prefix,assign=assign)
        def conds(self, **kwargs):
            out=old_conds(self,**kwargs)
            if kwargs.get('ideogram46_reference') is not None:
                out['ideogram46_reference']=comfy.conds.CONDRegular(kwargs['ideogram46_reference'])
            return out
        comfy.model_base.Ideogram4.load_model_weights=load
        comfy.model_base.Ideogram4.extra_conds=conds
        native._rebels46_installed=True

class ImageEdit:
    @classmethod
    def INPUT_TYPES(cls):
        return {'required':{'clip':('CLIP',),'vae':('VAE',),'image':('IMAGE',),'instruction':('STRING',{'multiline':True,'default':'Change the background to a snowy forest. Keep the subject unchanged.'})}, 'optional': {f'image_{i}': ('IMAGE',) for i in range(2,5)}}
    RETURN_TYPES=('CONDITIONING',)
    FUNCTION='encode'
    CATEGORY='Rebels/Ideogram46'
    def encode(self,clip,vae,image,instruction,image_2=None,image_3=None,image_4=None):
        if NATIVE_REFERENCES:
            images = [im for im in (image, image_2, image_3, image_4) if im is not None]
            refs = []
            total = 0
            for im in images:
                if im.shape[0] != 1:
                    raise ValueError('Each reference input must contain one image.')
                h, w = im.shape[1:3]
                h, w = max(32, round(h / 32) * 32), max(32, round(w / 32) * 32)
                total += (h // 32) * (w // 32)
                if total > 20480:
                    raise ValueError('Combined reference token limit exceeded (20480). Reduce reference resolution.')
                pixels = F.interpolate(im[:, :, :, :3].movedim(-1, 1), size=(h, w), mode='bicubic', align_corners=False).movedim(1, -1).clamp(0, 1)
                z = vae.encode(pixels)
                if z.ndim != 4 or z.shape[0] != 1 or z.shape[1] != 128 or z.shape[-2:] != (h // 16, w // 16):
                    raise ValueError('Use the compatible Flux2 VAE with packed 128-channel latents.')
                refs.append(z)
            # Native Ideogram 4.6 drops the final three assistant-template tokens.
            tokens = clip.tokenize('<|im_start|>user\n' + instruction + '<|im_end|>\n<|im_start|>assistant\n')
            conditioning = clip.encode_from_tokens_scheduled(tokens)
            return (node_helpers.conditioning_set_values(conditioning, {'reference_latents': refs}, append=True),)
        images = [im for im in (image,image_2,image_3,image_4) if im is not None]
        blocks = []
        offset = 0
        total = 0
        for im in images:
            if im.shape[0] != 1:
                raise ValueError('Each reference input must contain one image.')
            h,w = im.shape[1:3]
            h,w = max(32,round(h/32)*32),max(32,round(w/32)*32)
            total += (h//32)*(w//32)
            if total > 20480:
                raise ValueError('Combined reference token limit exceeded (20480). Reduce reference resolution.')
            pixels=F.interpolate(im[:,:,:,:3].movedim(-1,1),size=(h,w),mode='bicubic',align_corners=False).movedim(1,-1).clamp(0,1)
            z=vae.encode(pixels)
            if z.ndim!=4 or z.shape[1]!=128 or z.shape[0]!=1:
                raise ValueError('Use the compatible Flux2 VAE with packed 128-channel latents.')
            rh,rw=z.shape[-2:]
            if (rh,rw)!=(h//16,w//16):
                raise ValueError('Unexpected VAE latent dimensions.')
            z=z.reshape(1,32,2,2,rh,rw).permute(0,1,4,2,5,3).reshape(1,32,rh*2,rw*2)
            gh,gw=rh//2,rw//2
            z=z.reshape(1,32,gh,4,gw,4).permute(0,2,4,3,5,1).reshape(1,-1,512).float()
            yy,xx=torch.meshgrid(torch.arange(gh,device=z.device),torch.arange(gw,device=z.device),indexing='ij')
            positions=torch.stack((torch.zeros_like(yy),yy,xx),-1).reshape(1,-1,3)+offset
            blocks.append(torch.cat((z,positions.float()),dim=-1).cpu())
            offset += max(gh,gw)+1
        ref=torch.cat(blocks,dim=1)
        tokens=clip.tokenize('<|im_start|>user\n'+instruction+'<|im_end|>\n')
        conditioning=clip.encode_from_tokens_scheduled(tokens)
        return (node_helpers.conditioning_set_values(conditioning,{'ideogram46_reference':ref}),)

class Snapback:
    @classmethod
    def INPUT_TYPES(cls):
        return {'required':{'image':('IMAGE',),'reference':('IMAGE',),'threshold':('FLOAT',{'default':15.,'min':0.,'max':255.}),'blur':('FLOAT',{'default':8.,'min':0.,'max':64.}),'feather':('FLOAT',{'default':60.,'min':0.,'max':256.})}}
    RETURN_TYPES=('IMAGE',)
    FUNCTION='restore'
    CATEGORY='Rebels/Ideogram46'
    def restore(self,image,reference,threshold,blur,feather):
        import cv2
        import numpy as np
        result=[]
        for i,out in enumerate(image):
            a=out.detach().cpu().numpy(); r=reference[min(i,len(reference)-1)].detach().cpu().numpy()
            if a.shape!=r.shape: raise ValueError('Snapback requires matching output and reference sizes.')
            d=np.abs(a-r).mean(-1)*255
            if blur>0: d=cv2.GaussianBlur(d,(0,0),blur)
            core=(d>=threshold).astype(np.uint8)
            if feather>0:
                alpha=np.clip(1-cv2.distanceTransform(1-core,cv2.DIST_L2,5)/feather,0,1); alpha=alpha*alpha*(3-2*alpha)
            else: alpha=core.astype(np.float32)
            result.append(torch.from_numpy((r*(1-alpha[...,None])+a*alpha[...,None]).astype(np.float32)))
        return (torch.stack(result),)

NODE_CLASS_MAPPINGS={'RebelsIdeogram46ImageEdit':ImageEdit,'RebelsIdeogram46Snapback':Snapback}
NODE_DISPLAY_NAME_MAPPINGS={'RebelsIdeogram46ImageEdit':'Ideogram 4.6 Image Edit','RebelsIdeogram46Snapback':'Ideogram 4.6 Snapback'}
